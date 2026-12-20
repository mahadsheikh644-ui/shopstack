import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from alembic.config import Config


def order(client, product, quantity):
    items = [{"product_id": product["id"], "quantity": quantity}]
    return client.post("/orders", json={"customer_name": "Sara", "items": items})


def stock(client, product):
    return client.get(f"/products/{product['id']}").json()["stock"]


def test_models_match_migrations():
    command.check(Config("alembic.ini"))


def test_login_is_required(anonymous):
    for path in ("/products", "/orders", "/auth/me"):
        assert anonymous.get(path).status_code == 401
    anonymous.headers["Authorization"] = "Bearer nonsense"
    assert anonymous.get("/products").status_code == 401


def test_wrong_password_and_unknown_email_look_the_same(admin, anonymous):
    wrong = anonymous.post("/auth/token", data={"username": "admin@example.com", "password": "x"})
    unknown = anonymous.post("/auth/token", data={"username": "no@example.com", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_staff_cannot_do_admin_tasks(staff, product):
    data = {"sku": "X", "name": "X", "price": "1"}
    user = {"email": "new@example.com", "password": "long-password", "role": "admin"}
    assert staff.post("/products", json=data).status_code == 403
    assert staff.put(f"/products/{product['id']}", json=data).status_code == 403
    assert staff.post(f"/products/{product['id']}/stock", json={"change": 5}).status_code == 403
    assert staff.post("/auth/users", json=user).status_code == 403


def test_admin_creates_user_once_without_leaking_the_hash(admin):
    user = {"email": "New@Example.com", "password": "long-password"}
    response = admin.post("/auth/users", json=user)
    assert response.status_code == 201
    assert response.json().keys() == {"id", "email", "role"}
    assert response.json()["email"] == "new@example.com"
    assert admin.post("/auth/users", json=user).status_code == 409


@pytest.mark.parametrize(
    "change", [{"price": "-1"}, {"price": "1.999"}, {"stock": -1}, {"sku": " "}]
)
def test_bad_products_are_rejected(admin, change):
    data = {"sku": "A", "name": "A", "price": "1", "stock": 1} | change
    assert admin.post("/products", json=data).status_code == 422


def test_duplicate_sku_is_rejected(admin, product):
    data = {"sku": product["sku"], "name": "Other", "price": "1"}
    assert admin.post("/products", json=data).status_code == 409


def test_stock_changes_but_never_below_zero(admin, product):
    url = f"/products/{product['id']}/stock"
    assert admin.post(url, json={"change": -4}).json()["stock"] == 6
    assert admin.post(url, json={"change": -7}).status_code == 409
    assert stock(admin, product) == 6


def test_low_stock_filter(admin, product):
    assert admin.get("/products?low_stock=9").json() == []
    assert len(admin.get("/products?low_stock=10").json()) == 1


def test_order_takes_stock_and_keeps_its_price(admin, staff, product):
    created = order(staff, product, 3)
    assert created.status_code == 201
    assert created.json()["total"] == "13.50"
    assert stock(staff, product) == 7
    admin.put(f"/products/{product['id']}", json={"name": "Green tea", "price": "9.00"})
    later = staff.get(f"/orders/{created.json()['id']}").json()
    assert later["total"] == "13.50"
    assert later["items"][0]["unit_price"] == "4.50"


def test_failed_order_changes_nothing(admin, product):
    items = [{"product_id": product["id"], "quantity": 1}, {"product_id": 999999, "quantity": 1}]
    response = admin.post("/orders", json={"customer_name": "Sara", "items": items})
    assert response.status_code == 404
    assert order(admin, product, 11).status_code == 409
    assert stock(admin, product) == 10
    assert admin.get("/orders").json() == []


def test_repeated_product_is_added_up_before_checking_stock(admin, product):
    items = [{"product_id": product["id"], "quantity": 6}] * 2
    response = admin.post("/orders", json={"customer_name": "Sara", "items": items})
    assert response.status_code == 409
    assert stock(admin, product) == 10


def test_pay_issues_one_invoice(staff, product):
    order_id = order(staff, product, 2).json()["id"]
    assert staff.get(f"/orders/{order_id}/invoice").status_code == 404
    invoice = staff.post(f"/orders/{order_id}/pay").json()
    assert invoice["total"] == "9.00"
    assert staff.get(f"/orders/{order_id}/invoice").json()["number"] == invoice["number"]
    assert staff.post(f"/orders/{order_id}/pay").status_code == 409
    assert staff.post(f"/orders/{order_id}/cancel").status_code == 409
    assert len(staff.get("/orders?status=paid").json()) == 1


def test_cancel_returns_stock_once(staff, product):
    order_id = order(staff, product, 4).json()["id"]
    assert staff.post(f"/orders/{order_id}/cancel").json()["status"] == "cancelled"
    assert staff.post(f"/orders/{order_id}/cancel").status_code == 409
    assert stock(staff, product) == 10


@pytest.mark.skipif("TEST_DATABASE_URL" not in os.environ, reason="needs PostgreSQL")
def test_simultaneous_orders_never_oversell(staff, product):
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda _: order(staff, product, 1).status_code, range(25)))
    assert codes.count(201) == 10
    assert codes.count(409) == 15
    assert stock(staff, product) == 0


def test_health_and_metrics(admin, product):
    assert admin.get("/health").json() == {"status": "ok"}
    assert admin.get("/ready").json() == {"status": "ready"}
    admin.get(f"/products/{product['id']}")
    admin.get("/no-such-page")
    metrics = admin.get("/metrics").text
    assert 'path="/products/{product_id}",status="200"' in metrics
    assert 'path="unmatched",status="404"' in metrics
    assert "/no-such-page" not in metrics

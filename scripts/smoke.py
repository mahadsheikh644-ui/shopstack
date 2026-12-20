"""Check a running test stack end to end. It adds a product and an order.

Usage: ADMIN_EMAIL=... ADMIN_PASSWORD=... python scripts/smoke.py [http://localhost:8080]
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
PROMETHEUS = "http://localhost:9090"
headers = {}


def call(url, data=None):
    body = data if data is None or isinstance(data, bytes) else json.dumps(data).encode()
    kind = "application/x-www-form-urlencoded" if isinstance(data, bytes) else "application/json"
    request = urllib.request.Request(url, body, headers | {"Content-Type": kind})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        sys.exit(1)


def login(password):
    form = {"username": os.environ["ADMIN_EMAIL"], "password": password}
    return call(f"{BASE}/auth/token", urllib.parse.urlencode(form).encode())


status, body = call(f"{BASE}/ready")
check("API and database are ready", status == 200, body)
check("metrics are hidden from outside", call(f"{BASE}/metrics")[0] == 404)
check("login is required", call(f"{BASE}/products")[0] == 401)

status, body = login(os.environ["ADMIN_PASSWORD"])
check("admin can log in", status == 200, body)
headers["Authorization"] = "Bearer " + json.loads(body)["access_token"]

product = {"sku": f"SMOKE-{time.time_ns()}", "name": "Test", "price": "2.50", "stock": 5}
status, body = call(f"{BASE}/products", product)
check("product is created", status == 201, body)
items = [{"product_id": json.loads(body)["id"], "quantity": 2}]
status, body = call(f"{BASE}/orders", {"customer_name": "Smoke test", "items": items})
check("order is placed", status == 201, body)
status, body = call(f"{BASE}/orders/{json.loads(body)['id']}/pay", {})
check("invoice is issued", status == 200 and json.loads(body)["total"] == "5.00", body)

query = urllib.parse.urlencode({"query": 'shopstack_orders_total{event="paid"} > 0'})
for _ in range(20):  # Prometheus collects every 15 seconds.
    _, body = call(f"{PROMETHEUS}/api/v1/query?{query}")
    if json.loads(body)["data"]["result"]:
        break
    time.sleep(2)
check("Prometheus recorded the order", bool(json.loads(body)["data"]["result"]), body)
_, body = call(f"{PROMETHEUS}/api/v1/rules")
rules = [r["health"] for g in json.loads(body)["data"]["groups"] for r in g["rules"]]
check("alert rules are loaded", len(rules) == 3 and "err" not in rules, body)
check("Grafana is healthy", call("http://localhost:3000/api/health")[0] == 200)

codes = [login("wrong")[0] for _ in range(12)]
check("repeated logins are blocked", 429 in codes, codes)
print("All checks passed")

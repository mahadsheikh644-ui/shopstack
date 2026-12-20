import logging

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.metrics import MetricsMiddleware
from app.routers import auth, orders, products
from app.security import Db

log = logging.getLogger("uvicorn.error")

app = FastAPI(
    title="ShopStack API", version="1.0.0", description="Inventory, orders and invoices for shops."
)
app.add_middleware(MetricsMiddleware)
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(orders.router)


@app.get("/health", tags=["ops"])
def health():
    """The process is running."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready(db: Db):
    """The process can reach its database."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.exception("Readiness check failed")
        raise HTTPException(503, "Database unavailable") from None
    return {"status": "ready"}


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Scraped by Prometheus inside the Docker network. Nginx blocks it from outside."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

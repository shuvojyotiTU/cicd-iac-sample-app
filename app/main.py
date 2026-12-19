"""Small items API used to demonstrate a production-style delivery pipeline.

Endpoints
  GET  /healthz        liveness  (process is up)
  GET  /readyz         readiness (dependencies are usable)
  GET  /metrics        Prometheus metrics
  GET  /api/items      list items
  POST /api/items      create an item {"name": "..."}
  GET  /api/items/<id> read one item
"""

import logging
import os
import time
import uuid

from flask import Flask, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

log = logging.getLogger("app")


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        MAX_ITEMS=int(os.getenv("MAX_ITEMS", "1000")),
        VERSION=os.getenv("APP_VERSION", "dev"),
    )
    if config:
        app.config.update(config)

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")

    # Each app gets its own registry so tests can create many apps without duplicate-metric errors.
    registry = CollectorRegistry()
    requests_total = Counter(
        "http_requests_total", "HTTP requests", ["method", "route", "status"], registry=registry
    )
    latency = Histogram(
        "http_request_duration_seconds",
        "Request latency in seconds",
        ["route"],
        registry=registry,
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5),
    )
    items: dict[str, dict] = {}

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()
        g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))

    @app.after_request
    def record(response):
        route = request.url_rule.rule if request.url_rule else "unmatched"
        requests_total.labels(request.method, route, response.status_code).inc()
        latency.labels(route).observe(time.perf_counter() - g.start)
        response.headers["X-Request-ID"] = g.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=app.config["VERSION"])

    @app.get("/readyz")
    def readyz():
        return jsonify(status="ready", items=len(items))

    @app.get("/metrics")
    def metrics():
        return generate_latest(registry), 200, {"Content-Type": CONTENT_TYPE_LATEST}

    @app.get("/api/items")
    def list_items():
        return jsonify(list(items.values()))

    @app.post("/api/items")
    def create_item():
        payload = request.get_json(silent=True) or {}
        name = payload.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 100:
            return jsonify(error="name must be a non-empty string up to 100 characters"), 400
        if len(items) >= app.config["MAX_ITEMS"]:
            return jsonify(error="item limit reached"), 429
        item = {"id": str(uuid.uuid4()), "name": name.strip()}
        items[item["id"]] = item
        log.info("created item id=%s request_id=%s", item["id"], g.request_id)
        return jsonify(item), 201

    @app.get("/api/items/<item_id>")
    def get_item(item_id):
        item = items.get(item_id)
        if item is None:
            return jsonify(error="not found"), 404
        return jsonify(item)

    return app


app = create_app()

import json
import logging
from datetime import UTC, datetime
from time import perf_counter

import structlog
from prometheus_client import Counter, Histogram

logging.basicConfig(level=logging.INFO, format="%(message)s")
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.JSONRenderer(),
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logger = structlog.get_logger("guestbook")

REQUESTS = Counter(
    "guestbook_http_requests_total", "HTTP requests", ["method", "route", "status"]
)
DURATION = Histogram(
    "guestbook_http_request_duration_seconds", "HTTP request duration", ["method", "route"]
)
INTERNAL_ROUTES = {"/health", "/ready", "/metrics", "/alerts/webhook"}
HTTP_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"}


async def observe_request(request, call_next):
    started = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = getattr(request.scope.get("route"), "path", "unmatched")
        method = request.method if request.method in HTTP_METHODS else "OTHER"
        elapsed = perf_counter() - started
        if route not in INTERNAL_ROUTES:
            REQUESTS.labels(method, route, str(status)).inc()
            DURATION.labels(method, route).observe(elapsed)
        logger.info(
            "http_request",
            method=method,
            route=route,
            status=status,
            duration_ms=round(elapsed * 1000, 3),
        )


class ServerLogFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps(
            {
                "event": "server_log",
                "level": record.levelname.lower(),
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "message": record.getMessage(),
            }
        )

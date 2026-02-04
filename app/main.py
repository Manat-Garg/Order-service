import asyncio
import logging
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.responses import Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from .routers import orders
from .database import engine, Base
from .cache import init_redis, close_redis
from .events import user_events_listener
from .config import settings
from .logging_utils import (
    get_trace_id,
    reset_trace_id,
    set_trace_id,
    setup_logging,
)
from .metrics import registry, record_http_request

setup_logging()
logger = logging.getLogger("order_service.main")

app = FastAPI(title="Order Service (Team 2)")
app.include_router(orders.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)


@app.middleware("http")
async def trace_id_middleware(request: Request, call_next):
    """Ensure every request has a trace/correlation ID and propagate downstream."""
    incoming_trace = request.headers.get(settings.TRACE_HEADER_NAME) or request.headers.get("X-Correlation-ID")
    trace_id = incoming_trace or uuid.uuid4().hex
    token = set_trace_id(trace_id)
    request.state.trace_id = trace_id
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "request.failed",
            extra={
                "method": request.method,
                "path": request.url.path,
            },
        )
        raise
    finally:
        reset_trace_id(token)

    response.headers[settings.TRACE_HEADER_NAME] = trace_id
    return response


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    """Middleware to track HTTP metrics"""
    start_time = time.time()
    
    # Process request
    try:
        response = await call_next(request)
        status = response.status_code
    except Exception:
        status = 500
        duration = time.time() - start_time
        endpoint = request.url.path
        method = request.method
        record_http_request(method=method, endpoint=endpoint, status=status, duration=duration)
        duration_ms = round(duration * 1000, 2)
        client_host = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        logger.error(
            "request.exception",
            extra={
                "method": method,
                "path": endpoint,
                "status_code": status,
                "duration_ms": duration_ms,
                "client_ip": client_host,
                "user_agent": user_agent,
                "trace_id": getattr(request.state, "trace_id", get_trace_id()),
            },
        )
        raise

    # Record metrics
    duration = time.time() - start_time
    endpoint = request.url.path
    method = request.method
    
    record_http_request(method=method, endpoint=endpoint, status=status, duration=duration)
    duration_ms = round(duration * 1000, 2)
    client_host = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    log_extra = {
        "method": method,
        "path": endpoint,
        "status_code": status,
        "duration_ms": duration_ms,
        "client_ip": client_host,
        "user_agent": user_agent,
        "trace_id": getattr(request.state, "trace_id", get_trace_id()),
    }

    if duration_ms > settings.SLOW_REQUEST_THRESHOLD_MS:
        logger.warning("request.slow", extra=log_extra)
    else:
        logger.info("request.complete", extra=log_extra)
    
    return response


@app.on_event("startup")
async def startup():
    # create DB tables if not present (simple approach)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await init_redis()
    # start background task to listen for user_events
    loop = asyncio.get_event_loop()
    app.state.user_events_task = loop.create_task(user_events_listener(loop))


@app.on_event("shutdown")
async def shutdown():
    task = getattr(app.state, "user_events_task", None)
    if task:
        task.cancel()
        try:
            await task
        except Exception:
            pass
    await close_redis()

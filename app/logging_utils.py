import json
import logging
import logging.config
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from .config import settings

_trace_id_ctx: ContextVar[Optional[str]] = ContextVar("trace_id", default=None)
_RESERVED_LOG_KEYS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
}
_LOGGING_CONFIGURED = False


def set_trace_id(trace_id: str) -> Token:
    """Bind the active trace ID to the current context."""
    return _trace_id_ctx.set(trace_id)


def reset_trace_id(token: Token) -> None:
    """Reset the trace ID context to a previous token."""
    _trace_id_ctx.reset(token)


def get_trace_id() -> Optional[str]:
    """Return the active trace ID if one is bound."""
    return _trace_id_ctx.get()


class TraceIdFilter(logging.Filter):
    """Inject trace, service, and environment metadata into every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id()
        record.service = settings.SERVICE_NAME
        record.environment = settings.ENVIRONMENT
        return True


class JsonLogFormatter(logging.Formatter):
    """Render log records as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:  # type: ignore[override]
        log_entry: Dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": getattr(record, "service", settings.SERVICE_NAME),
            "environment": getattr(record, "environment", settings.ENVIRONMENT),
        }

        trace_id = getattr(record, "trace_id", None)
        if trace_id:
            log_entry["trace_id"] = trace_id

        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)

        for key, value in record.__dict__.items():
            if key in _RESERVED_LOG_KEYS:
                continue
            if key in log_entry:
                continue
            if value is None:
                continue
            log_entry[key] = value

        return json.dumps(log_entry, default=str)


def setup_logging() -> None:
    """Configure application-wide structured logging once."""
    global _LOGGING_CONFIGURED
    if _LOGGING_CONFIGURED:
        return

    log_level = settings.LOG_LEVEL.upper()
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {
            "trace_filter": {
                "()": TraceIdFilter,
            }
        },
        "formatters": {
            "json": {
                "()": JsonLogFormatter,
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "filters": ["trace_filter"],
                "stream": "ext://sys.stdout",
            }
        },
        "root": {
            "level": log_level,
            "handlers": ["console"],
        },
        "loggers": {
            "uvicorn": {
                "handlers": ["console"],
                "level": log_level,
                "propagate": False,
            },
            "uvicorn.error": {
                "handlers": ["console"],
                "level": log_level,
                "propagate": False,
            },
            "uvicorn.access": {
                "handlers": ["console"],
                "level": log_level,
                "propagate": False,
            },
        },
    }

    logging.config.dictConfig(logging_config)
    _LOGGING_CONFIGURED = True
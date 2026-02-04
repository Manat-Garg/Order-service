import asyncio
import json
import logging
import uuid
from typing import Optional

import httpx
from redis.asyncio import Redis

from .cache import redis
from .config import settings
from .logging_utils import get_trace_id, reset_trace_id, set_trace_id
from .metrics import record_event_consumed, record_event_published

# channel names
ORDER_CHANNEL = "order_events"
USER_CHANNEL = "user_events"

# simple in-memory store of known user ids (kept in sync by consuming user events)
known_users = set()
logger = logging.getLogger("order_service.events")


async def publish_order_event(event: dict, trace_id: Optional[str] = None):
    """Publish an order domain event with trace propagation."""
    if redis is None:
        logger.warning(
            "event.publish.redis_unavailable",
            extra={"event_type": event.get("action")},
        )
        return

    current_trace = get_trace_id()
    active_trace = trace_id or current_trace or uuid.uuid4().hex
    token = None
    if trace_id or not current_trace:
        token = set_trace_id(active_trace)

    event_with_trace = {**event, "trace_id": active_trace}
    payload = json.dumps(event_with_trace, default=str)
    event_type = event_with_trace.get("action", "unknown")

    try:
        await redis.publish(ORDER_CHANNEL, payload)
        record_event_published(event_type=event_type)
        logger.info(
            "event.published",
            extra={
                "event_type": event_type,
                "order_id": event_with_trace.get("order_id"),
                "user_id": event_with_trace.get("user_id"),
            },
        )
    finally:
        if token:
            reset_trace_id(token)


async def fetch_user_from_team1(user_id: int) -> bool:
    """Call Team 1's user API with trace propagation."""
    url = f"{settings.TEAM1_USER_API}/users/{user_id}"
    headers = {settings.TRACE_HEADER_NAME: get_trace_id() or uuid.uuid4().hex}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url, headers=headers)
            return response.status_code == 200
    except Exception:
        logger.exception(
            "user.fetch.failed",
            extra={"user_id": user_id},
        )
        return False


async def handle_user_event_message(payload: dict):
    """Mutate the known user cache and log the update."""
    action = payload.get("action")
    user_id = payload.get("user_id")
    if action == "user_created":
        known_users.add(user_id)
    elif action == "user_deleted":
        known_users.discard(user_id)
    elif action == "user_updated":
        known_users.add(user_id)

    logger.info(
        "event.user.update",
        extra={
            "event_type": action,
            "user_id": user_id,
        },
    )


async def user_events_listener(loop: asyncio.AbstractEventLoop):
    """Subscribe to the user event channel and maintain local user cache."""
    del loop
    subscriber = Redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    pubsub = subscriber.pubsub()
    await pubsub.subscribe(USER_CHANNEL)
    try:
        async for message in pubsub.listen():
            if message is None:
                await asyncio.sleep(0.1)
                continue
            if message.get("type") != "message":
                continue
            data = message.get("data")
            trace_token = None
            event_type = "unknown"
            try:
                payload = json.loads(data)
                event_type = payload.get("action", "unknown")
                trace_id = payload.get("trace_id")
                if trace_id:
                    trace_token = set_trace_id(trace_id)
                await handle_user_event_message(payload)
                record_event_consumed(event_type=event_type, status="success")
            except Exception:
                record_event_consumed(event_type=event_type, status="error")
                logger.exception(
                    "event.user.consume_failed",
                    extra={"raw": data, "event_type": event_type},
                )
            finally:
                if trace_token:
                    reset_trace_id(trace_token)
    finally:
        await pubsub.unsubscribe(USER_CHANNEL)
        await pubsub.close()
        await subscriber.close()

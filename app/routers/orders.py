import logging
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from ..database import get_session
from .. import crud, schemas
from ..cache import cache_get, cache_set, cache_delete
from ..config import settings
from ..events import publish_order_event, known_users, fetch_user_from_team1
from ..logging_utils import get_trace_id
from ..metrics import (
    record_order_created,
    record_order_processed,
    update_active_orders,
)

router = APIRouter(prefix="/orders", tags=["orders"])
logger = logging.getLogger("order_service.orders")


async def validate_user(user_id: int) -> bool:
    if user_id in known_users:
        return True
    # fallback to Team1 API call
    return await fetch_user_from_team1(user_id)


@router.post("/", response_model=schemas.OrderOut, status_code=201)
async def create_order(order_in: schemas.OrderCreate, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_session)):
    # validate user exists
    ok = await validate_user(order_in.user_id)
    if not ok:
        logger.warning(
            "order.api.create.user_missing",
            extra={"user_id": order_in.user_id},
        )
        raise HTTPException(status_code=400, detail="user not found")
    obj = await crud.create_order(db, order_in)
    record_order_created(status=obj.status)
    active = await crud.count_active_orders(db)
    update_active_orders(active)
    trace_id = get_trace_id()
    event_payload = {
        "action": "order_created",
        "order_id": obj.order_id,
        "user_id": obj.user_id,
        "status": obj.status,
    }
    background_tasks.add_task(publish_order_event, event_payload, trace_id)
    # invalidate list cache
    await cache_delete("orders:all")
    logger.info(
        "order.api.create",
        extra={
            "order_id": obj.order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return obj


@router.get("/", response_model=List[schemas.OrderOut])
async def list_orders(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_session)):
    cache_key = f"orders:all:skip={skip}:limit={limit}"
    cached = await cache_get(cache_key)
    if cached is not None:
        return cached
    objs = await crud.list_orders(db, skip=skip, limit=limit)
    out = [schemas.OrderOut.from_orm(o).dict() for o in objs]
    await cache_set(cache_key, out, ttl=settings.CACHE_TTL)
    return out


@router.get("/{order_id}", response_model=schemas.OrderOut)
async def get_order(order_id: int, db: AsyncSession = Depends(get_session)):
    cache_key = f"orders:{order_id}"
    cached = await cache_get(cache_key)
    if cached is not None:
        return cached
    obj = await crud.get_order(db, order_id)
    if not obj:
        raise HTTPException(status_code=404, detail="order not found")
    out = schemas.OrderOut.from_orm(obj).dict()
    await cache_set(cache_key, out, ttl=settings.CACHE_TTL)
    return out


@router.put("/{order_id}", response_model=schemas.OrderOut)
async def update_order(order_id: int, order_in: schemas.OrderUpdate, db: AsyncSession = Depends(get_session)):
    obj = await crud.update_order(db, order_id, order_in)
    if not obj:
        raise HTTPException(status_code=404, detail="order not found")
    # invalidate caches
    await cache_delete(f"orders:{order_id}")
    await cache_delete("orders:all")
    active = await crud.count_active_orders(db)
    update_active_orders(active)
    logger.info(
        "order.api.update",
        extra={
            "order_id": order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return obj


@router.delete("/{order_id}", status_code=204)
async def delete_order(order_id: int, db: AsyncSession = Depends(get_session)):
    ok = await crud.delete_order(db, order_id)
    if not ok:
        raise HTTPException(status_code=404, detail="order not found")
    await cache_delete(f"orders:{order_id}")
    await cache_delete("orders:all")
    active = await crud.count_active_orders(db)
    update_active_orders(active)
    record_order_processed(result="success")
    logger.info(
        "order.api.delete",
        extra={
            "order_id": order_id,
        },
    )
    return None


@router.post("/{order_id}/confirm", response_model=schemas.OrderOut)
async def confirm_order(order_id: int, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_session)):
    obj = await crud.get_order(db, order_id)
    if not obj:
        raise HTTPException(status_code=404, detail="order not found")
    obj = await crud.update_order(db, order_id, schemas.OrderUpdate(status="confirmed"))
    record_order_processed(result="success")
    trace_id = get_trace_id()
    event_payload = {
        "action": "order_confirmed",
        "order_id": order_id,
        "user_id": obj.user_id,
        "status": obj.status,
    }
    background_tasks.add_task(publish_order_event, event_payload, trace_id)
    await cache_delete(f"orders:{order_id}")
    await cache_delete("orders:all")
    active = await crud.count_active_orders(db)
    update_active_orders(active)
    logger.info(
        "order.api.confirm",
        extra={
            "order_id": order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return obj


@router.post("/{order_id}/ship", response_model=schemas.OrderOut)
async def ship_order(order_id: int, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_session)):
    obj = await crud.get_order(db, order_id)
    if not obj:
        raise HTTPException(status_code=404, detail="order not found")
    obj = await crud.update_order(db, order_id, schemas.OrderUpdate(status="shipped"))
    record_order_processed(result="success")
    trace_id = get_trace_id()
    event_payload = {
        "action": "order_shipped",
        "order_id": order_id,
        "user_id": obj.user_id,
        "status": obj.status,
    }
    background_tasks.add_task(publish_order_event, event_payload, trace_id)
    await cache_delete(f"orders:{order_id}")
    await cache_delete("orders:all")
    active = await crud.count_active_orders(db)
    update_active_orders(active)
    logger.info(
        "order.api.ship",
        extra={
            "order_id": order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return obj

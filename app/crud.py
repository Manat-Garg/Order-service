import logging
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from .models import Order
from .schemas import OrderCreate, OrderUpdate
from decimal import Decimal
from typing import List, Optional
from .metrics import track_db_operation

logger = logging.getLogger("order_service.crud")


async def create_order(db: AsyncSession, order_in: OrderCreate) -> Order:
    with track_db_operation("INSERT", Order.__tablename__):
        obj = Order(
            user_id=order_in.user_id,
            status=order_in.status,
            total_amount=Decimal(order_in.total_amount),
        )
        db.add(obj)
        await db.commit()
        await db.refresh(obj)
    logger.info(
        "order.created",
        extra={
            "order_id": obj.order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return obj


async def get_order(db: AsyncSession, order_id: int) -> Optional[Order]:
    with track_db_operation("SELECT", Order.__tablename__):
        q = await db.get(Order, order_id)
    return q


async def list_orders(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Order]:
    with track_db_operation("SELECT", Order.__tablename__):
        result = await db.execute(select(Order).offset(skip).limit(limit))
    return result.scalars().all()


async def update_order(db: AsyncSession, order_id: int, order_in: OrderUpdate) -> Optional[Order]:
    with track_db_operation("SELECT", Order.__tablename__):
        obj = await db.get(Order, order_id)
    if not obj:
        return None
    previous_status = obj.status
    if order_in.status is not None:
        obj.status = order_in.status
    if order_in.total_amount is not None:
        obj.total_amount = Decimal(order_in.total_amount)
    with track_db_operation("UPDATE", Order.__tablename__):
        db.add(obj)
        await db.commit()
        await db.refresh(obj)
    logger.info(
        "order.updated",
        extra={
            "order_id": obj.order_id,
            "user_id": obj.user_id,
            "previous_status": previous_status,
            "status": obj.status,
        },
    )
    return obj


async def delete_order(db: AsyncSession, order_id: int) -> bool:
    with track_db_operation("SELECT", Order.__tablename__):
        obj = await db.get(Order, order_id)
    if not obj:
        return False
    with track_db_operation("DELETE", Order.__tablename__):
        await db.delete(obj)
        await db.commit()
    logger.info(
        "order.deleted",
        extra={
            "order_id": order_id,
            "user_id": obj.user_id,
            "status": obj.status,
        },
    )
    return True


async def count_active_orders(db: AsyncSession) -> int:
    """Count orders not yet shipped or cancelled."""
    active_statuses = tuple(status.lower() for status in ("pending", "confirmed", "processing"))
    with track_db_operation("SELECT", Order.__tablename__):
        result = await db.execute(
            select(func.count())
            .select_from(Order)
            .where(func.lower(Order.status).in_(active_statuses))
        )
    return result.scalar_one()

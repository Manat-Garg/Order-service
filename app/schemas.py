from pydantic import BaseModel, condecimal
from typing import Optional
from datetime import datetime


class OrderBase(BaseModel):
    user_id: int
    status: str
    total_amount: condecimal(max_digits=12, decimal_places=2)


class OrderCreate(OrderBase):
    pass


class OrderUpdate(BaseModel):
    status: Optional[str]
    total_amount: Optional[condecimal(max_digits=12, decimal_places=2)]


class OrderOut(OrderBase):
    order_id: int
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        orm_mode = True

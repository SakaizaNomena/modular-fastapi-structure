from typing import Optional

from pydantic import BaseModel


class StockCreate(BaseModel):
    remark: Optional[str] = None
    count: int
    category_id: int
    product_id: int


class StockResponse(BaseModel):
    id: int
    remark: Optional[str] = None
    count: int
    user_id: int
    category_id: int
    product_id: int


class StockUpdate(BaseModel):
    remark: Optional[str] = None
    count: Optional[int] = None
    category_id: Optional[int] = None
    product_id: Optional[int] = None

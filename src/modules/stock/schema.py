from typing import Optional

from pydantic import BaseModel


class StockCreate(BaseModel):
    name: str
    count: int
    category_id: int


class StockResponse(BaseModel):
    id: int
    name: str
    count: int
    category_id: int


class StockUpdate(BaseModel):
    name: Optional[str] = None
    count: Optional[int] = None
    category_id: Optional[int] = None

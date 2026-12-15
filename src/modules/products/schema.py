from typing import Optional

from pydantic import BaseModel


class ProductCreate(BaseModel):
    name: str
    price: float
    user_id: int


class ProductResponse(BaseModel):
    id: int
    name: str
    price: float
    user_id: int


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    user_id: Optional[int] = None

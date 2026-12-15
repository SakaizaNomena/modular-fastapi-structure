from typing import Optional

from pydantic import BaseModel


class ProductCreate(BaseModel):
    name: str
    price: float
    image_id: Optional[int] = None


class ProductResponse(BaseModel):
    id: int
    name: str
    price: float
    user_id: int
    image_id: Optional[int] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    image_id: Optional[int] = None

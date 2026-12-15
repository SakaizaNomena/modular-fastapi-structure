from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class CategoryCreate(BaseModel):
    nom: str


class CategoryResponse(BaseModel):
    id: int
    user_id: int
    nom: str
    created_at: datetime
    updated_at: datetime


class CategoryUpdate(BaseModel):
    nom: Optional[str] = None

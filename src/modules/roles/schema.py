from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class RoleCreate(BaseModel):
    nom: str


class RoleResponse(BaseModel):
    id: int
    nom: str
    created_at: datetime
    updated_at: datetime


class RoleUpdate(BaseModel):
    nom: Optional[str] = None

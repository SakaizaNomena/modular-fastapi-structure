from pydantic import BaseModel
from typing import Optional


class StockCreate(BaseModel):
    name: str
    count: int
    categorie: str

class StockResponse(BaseModel):
    id: int
    name: str
    count: int
    categorie: str

class StockUpdate(BaseModel):
    name: Optional[str] = None
    count: Optional[int] = None
    categorie: Optional[str] = None
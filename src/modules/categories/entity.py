from dataclasses import dataclass
from datetime import datetime


@dataclass
class Category:
    id: int | None
    user_id: int
    nom: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

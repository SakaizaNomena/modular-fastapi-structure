from dataclasses import dataclass
from datetime import datetime


@dataclass
class Category:
    id: int | None
    nom: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

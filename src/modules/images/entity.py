from dataclasses import dataclass
from datetime import datetime


@dataclass
class Image:
    id: int | None
    filename: str
    original_name: str
    content_type: str
    size: int
    user_id: int
    created_at: datetime | None = None
    updated_at: datetime | None = None

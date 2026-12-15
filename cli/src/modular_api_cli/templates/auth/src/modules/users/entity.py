from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    id: int | None
    name: str
    email: str
    hashed_password: str
    role_id: int
    role_name: str
    created_at: datetime | None = None
    updated_at: datetime | None = None

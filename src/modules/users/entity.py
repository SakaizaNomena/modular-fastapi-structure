from dataclasses import dataclass


@dataclass
class User:
    id: int | None
    name: str
    email: str
    hashed_password: str | None = None
    role_id: int | None = None
    image_id: int | None = None

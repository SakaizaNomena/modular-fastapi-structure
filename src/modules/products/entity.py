from dataclasses import dataclass


@dataclass
class Product:
    id: int | None
    name: str
    price: float
    user_id: int
    image_id: int | None = None

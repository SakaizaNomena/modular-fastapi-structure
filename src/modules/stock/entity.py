from dataclasses import dataclass

@dataclass
class Stock:
    id: int | None
    name: str
    count: int
    categorie: str
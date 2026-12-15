from dataclasses import dataclass


@dataclass
class Stock:
    id: int | None
    remark: str | None
    count: int
    category_id: int
    product_id: int

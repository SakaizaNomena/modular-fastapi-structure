from dataclasses import dataclass


@dataclass
class Stock:
    id: int | None
    remark: str | None
    count: int
    user_id: int
    category_id: int
    product_id: int

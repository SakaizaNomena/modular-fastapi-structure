from typing import List

from .entity import Stock
from .repository import StockRepository
from .schema import StockCreate, StockUpdate


class StockService:

    def __init__(self, repository: StockRepository):
        self.repository = repository

    async def create(self, stock: StockCreate) -> Stock:
        entity = Stock(
            id=None,
            name=stock.name,
            count=stock.count,
            category_id=stock.category_id,
        )
        return await self.repository.create(entity)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Stock]:
        return await self.repository.find_all(offset, limit)

    async def find_by_id(self, id: int) -> Stock:
        return await self.repository.find_by_id(id)

    async def find_by_category(self, category_id: int) -> List[Stock]:
        return await self.repository.find_by_category(category_id)

    async def update(self, id: int, stock: StockUpdate) -> Stock:
        return await self.repository.update(id, stock)

    async def delete(self, id: int) -> bool:
        return await self.repository.delete(id)

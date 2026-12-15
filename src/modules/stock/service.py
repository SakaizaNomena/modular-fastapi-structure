from typing import List

from src.core.exceptions import NotFoundException
from src.modules.categories.repository import CategoryRepository
from src.modules.products.repository import ProductRepository

from .entity import Stock
from .repository import StockRepository
from .schema import StockCreate, StockUpdate


class StockService:

    def __init__(
        self,
        repository: StockRepository,
        category_repository: CategoryRepository,
        product_repository: ProductRepository,
    ):
        self.repository = repository
        self.category_repository = category_repository
        self.product_repository = product_repository

    async def _ensure_category_exists(self, category_id: int, user_id: int) -> None:
        if not await self.category_repository.exists(category_id, user_id):
            raise NotFoundException(f"Category {category_id} not found")

    async def _ensure_product_exists(self, product_id: int, user_id: int) -> None:
        if not await self.product_repository.exists(product_id, user_id):
            raise NotFoundException(f"Product {product_id} not found")

    async def create(self, stock: StockCreate, user_id: int) -> Stock:
        await self._ensure_category_exists(stock.category_id, user_id)
        await self._ensure_product_exists(stock.product_id, user_id)

        entity = Stock(
            id=None,
            remark=stock.remark,
            count=stock.count,
            user_id=user_id,
            category_id=stock.category_id,
            product_id=stock.product_id,
        )
        return await self.repository.create(entity)

    async def find_all(self, user_id: int, offset: int = 0, limit: int = 10) -> List[Stock]:
        return await self.repository.find_all(user_id, offset, limit)

    async def find_by_id(self, id: int, user_id: int) -> Stock:
        return await self.repository.find_by_id(id, user_id)

    async def find_by_category(self, category_id: int, user_id: int) -> List[Stock]:
        return await self.repository.find_by_category(category_id, user_id)

    async def update(self, id: int, stock: StockUpdate, user_id: int) -> Stock:
        if stock.category_id is not None:
            await self._ensure_category_exists(stock.category_id, user_id)
        if stock.product_id is not None:
            await self._ensure_product_exists(stock.product_id, user_id)

        return await self.repository.update(id, stock, user_id)

    async def delete(self, id: int, user_id: int) -> bool:
        return await self.repository.delete(id, user_id)

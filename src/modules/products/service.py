from typing import List

from .entity import Product
from .repository import ProductRepository
from .schema import ProductCreate, ProductUpdate


class ProductService:

    def __init__(self, repository: ProductRepository):
        self.repository = repository

    async def create(self, data: ProductCreate, user_id: int) -> Product:
        product = Product(
            id=None,
            name=data.name,
            price=data.price,
            user_id=user_id,
        )

        return await self.repository.create(product)

    async def update(self, id: int, product: ProductUpdate, user_id: int) -> Product:
        return await self.repository.update(id, product, user_id)

    async def delete(self, id: int, user_id: int) -> bool:
        return await self.repository.delete(id, user_id)

    async def find_by_id(self, id: int, user_id: int) -> Product:
        return await self.repository.find_by_id(id, user_id)

    async def find_by_name(self, name: str, user_id: int) -> List[Product]:
        return await self.repository.find_by_name(name, user_id)

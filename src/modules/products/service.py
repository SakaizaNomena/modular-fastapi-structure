from typing import List

from src.core.exceptions import NotFoundException
from src.modules.users.repository import UserRepository

from .entity import Product
from .repository import ProductRepository
from .schema import ProductCreate, ProductUpdate


class ProductService:

    def __init__(
        self,
        repository: ProductRepository,
        user_repository: UserRepository,
    ):
        self.repository = repository
        self.user_repository = user_repository

    async def _ensure_user_exists(self, user_id: int) -> None:
        if not await self.user_repository.exists(user_id):
            raise NotFoundException(f"User {user_id} not found")

    async def create(self, data: ProductCreate) -> Product:
        await self._ensure_user_exists(data.user_id)

        product = Product(
            id=None,
            name=data.name,
            price=data.price,
            user_id=data.user_id,
        )

        return await self.repository.create(product)

    async def update(self, id: int, product: ProductUpdate) -> Product:
        if product.user_id is not None:
            await self._ensure_user_exists(product.user_id)

        return await self.repository.update(id, product)

    async def delete(self, id: int) -> bool:
        return await self.repository.delete(id)

    async def find_by_id(self, id: int) -> Product:
        return await self.repository.find_by_id(id)

    async def find_by_name(self, name: str) -> List[Product]:
        return await self.repository.find_by_name(name)

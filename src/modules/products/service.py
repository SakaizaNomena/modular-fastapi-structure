from typing import List

from src.core.exceptions import ConflictException
from src.modules.images.repository import ImageRepository

from .entity import Product
from .repository import ProductRepository
from .schema import ProductCreate, ProductUpdate


class ProductService:

    def __init__(
        self,
        repository: ProductRepository,
        image_repository: ImageRepository,
    ):
        self.repository = repository
        self.image_repository = image_repository

    async def create(self, data: ProductCreate, user_id: int) -> Product:
        if data.image_id is not None:
            await self.image_repository.find_by_id(data.image_id, user_id)

        product = Product(
            id=None,
            name=data.name,
            price=data.price,
            user_id=user_id,
            image_id=data.image_id,
        )

        return await self.repository.create(product)

    async def update(self, id: int, product: ProductUpdate, user_id: int) -> Product:
        if "image_id" in product.model_fields_set and product.image_id is not None:
            await self.image_repository.find_by_id(product.image_id, user_id)

        return await self.repository.update(id, product, user_id)

    async def delete(self, id: int, user_id: int) -> bool:
        if await self.repository.is_in_use(id):
            raise ConflictException("Product is used by stock entries")

        return await self.repository.delete(id, user_id)

    async def find_by_id(self, id: int, user_id: int) -> Product:
        return await self.repository.find_by_id(id, user_id)

    async def find_by_name(self, name: str, user_id: int) -> List[Product]:
        return await self.repository.find_by_name(name, user_id)

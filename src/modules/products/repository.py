from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException
from src.modules.stock.model import StockModel

from .entity import Product
from .model import ProductModel
from .schema import ProductUpdate


class ProductRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: ProductModel) -> Product:
        return Product(
            id=model.id,
            name=model.name,
            price=model.price,
            user_id=model.user_id,
            image_id=model.image_id,
        )

    async def create(self, product: Product) -> Product:
        model = ProductModel(
            name=product.name,
            price=product.price,
            user_id=product.user_id,
            image_id=product.image_id,
        )

        self.session.add(model)
        await self.session.flush()

        return self._to_entity(model)

    async def exists(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(ProductModel.id).where(
                ProductModel.id == id,
                ProductModel.user_id == user_id,
            )
        )

        return result.scalar_one_or_none() is not None

    async def find_by_id(self, id: int, user_id: int) -> Product:
        result = await self.session.execute(
            select(ProductModel).where(
                ProductModel.id == id,
                ProductModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_name(self, name: str, user_id: int) -> List[Product]:
        statement = select(ProductModel).where(
            ProductModel.name.ilike(f"%{name}%"),
            ProductModel.user_id == user_id,
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def is_in_use(self, id: int) -> bool:
        result = await self.session.execute(
            select(StockModel.id)
            .where(StockModel.product_id == id)
            .limit(1)
        )

        return result.scalar_one_or_none() is not None

    async def update(self, id: int, product: ProductUpdate, user_id: int) -> Product:
        result = await self.session.execute(
            select(ProductModel).where(
                ProductModel.id == id,
                ProductModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        if product.name is not None:
            model.name = product.name
        if product.price is not None:
            model.price = product.price
        if "image_id" in product.model_fields_set:
            model.image_id = product.image_id

        await self.session.flush()

        return self._to_entity(model)

    async def delete(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(ProductModel).where(
                ProductModel.id == id,
                ProductModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

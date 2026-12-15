from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException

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
        )

    async def create(self, product: Product) -> Product:
        model = ProductModel(
            name=product.name,
            price=product.price,
            user_id=product.user_id,
        )

        self.session.add(model)
        await self.session.flush()

        return self._to_entity(model)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Product]:
        statement = (
            select(ProductModel)
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def exists(self, id: int) -> bool:
        result = await self.session.execute(
            select(ProductModel.id).where(ProductModel.id == id)
        )

        return result.scalar_one_or_none() is not None

    async def find_by_id(self, id: int) -> Product:
        statement = (
            select(ProductModel)
            .where(ProductModel.id == id)
        )

        result = await self.session.execute(statement)
        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_name(self, name: str) -> List[Product]:
        statement = (
            select(ProductModel)
            .where(
                ProductModel.name.ilike(f"%{name}%")
            )
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def delete(self, id: int) -> bool:
        statement = (
            select(ProductModel)
            .where(ProductModel.id == id)
        )

        result = await self.session.execute(statement)
        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

    async def update(self, id: int, product: ProductUpdate) -> Product:
        statement = (
            select(ProductModel)
            .where(ProductModel.id == id)
        )

        result = await self.session.execute(statement)
        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        if product.name is not None:
            model.name = product.name
        if product.price is not None:
            model.price = product.price
        if product.user_id is not None:
            model.user_id = product.user_id

        await self.session.flush()

        return self._to_entity(model)

from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException

from .entity import Stock
from .model import StockModel
from .schema import StockUpdate


class StockRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: StockModel) -> Stock:
        return Stock(
            id=model.id,
            remark=model.remark,
            count=model.count,
            user_id=model.user_id,
            category_id=model.category_id,
            product_id=model.product_id,
        )

    async def create(self, stock: Stock) -> Stock:
        model = StockModel(
            remark=stock.remark,
            count=stock.count,
            user_id=stock.user_id,
            category_id=stock.category_id,
            product_id=stock.product_id,
        )

        self.session.add(model)
        await self.session.flush()

        return self._to_entity(model)

    async def find_all(self, user_id: int, offset: int = 0, limit: int = 10) -> List[Stock]:
        statement = (
            select(StockModel)
            .where(StockModel.user_id == user_id)
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def find_by_id(self, id: int, user_id: int) -> Stock:
        result = await self.session.execute(
            select(StockModel).where(
                StockModel.id == id,
                StockModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_category(self, category_id: int, user_id: int) -> List[Stock]:
        statement = select(StockModel).where(
            StockModel.category_id == category_id,
            StockModel.user_id == user_id,
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def update(self, id: int, stock: StockUpdate, user_id: int) -> Stock:
        result = await self.session.execute(
            select(StockModel).where(
                StockModel.id == id,
                StockModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        if "remark" in stock.model_fields_set:
            model.remark = stock.remark
        if stock.count is not None:
            model.count = stock.count
        if stock.category_id is not None:
            model.category_id = stock.category_id
        if stock.product_id is not None:
            model.product_id = stock.product_id

        await self.session.flush()

        return self._to_entity(model)

    async def delete(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(StockModel).where(
                StockModel.id == id,
                StockModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

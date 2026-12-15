from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException
from src.modules.stock.model import StockModel

from .entity import Category
from .model import CategoryModel
from .schema import CategoryUpdate


class CategoryRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: CategoryModel) -> Category:
        return Category(
            id=model.id,
            user_id=model.user_id,
            nom=model.nom,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, category: Category) -> Category:
        model = CategoryModel(
            user_id=category.user_id,
            nom=category.nom,
        )

        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def find_all(self, user_id: int, offset: int = 0, limit: int = 10) -> List[Category]:
        statement = (
            select(CategoryModel)
            .where(CategoryModel.user_id == user_id)
            .offset(offset)
            .limit(limit)
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def exists(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(CategoryModel.id).where(
                CategoryModel.id == id,
                CategoryModel.user_id == user_id,
            )
        )

        return result.scalar_one_or_none() is not None

    async def exists_by_nom(self, nom: str, user_id: int, exclude_id: int | None = None) -> bool:
        statement = select(CategoryModel.id).where(
            CategoryModel.nom == nom,
            CategoryModel.user_id == user_id,
        )

        if exclude_id is not None:
            statement = statement.where(CategoryModel.id != exclude_id)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none() is not None

    async def find_by_id(self, id: int, user_id: int) -> Category:
        result = await self.session.execute(
            select(CategoryModel).where(
                CategoryModel.id == id,
                CategoryModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def is_in_use(self, id: int) -> bool:
        result = await self.session.execute(
            select(StockModel.id)
            .where(StockModel.category_id == id)
            .limit(1)
        )

        return result.scalar_one_or_none() is not None

    async def update(self, id: int, category: CategoryUpdate, user_id: int) -> Category:
        result = await self.session.execute(
            select(CategoryModel).where(
                CategoryModel.id == id,
                CategoryModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        if category.nom is not None:
            model.nom = category.nom

        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def delete(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(CategoryModel).where(
                CategoryModel.id == id,
                CategoryModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException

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
            nom=model.nom,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, category: Category) -> Category:
        model = CategoryModel(nom=category.nom)

        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Category]:
        statement = select(CategoryModel).offset(offset).limit(limit)

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def exists(self, id: int) -> bool:
        result = await self.session.execute(
            select(CategoryModel.id).where(CategoryModel.id == id)
        )

        return result.scalar_one_or_none() is not None

    async def exists_by_nom(self, nom: str, exclude_id: int | None = None) -> bool:
        statement = select(CategoryModel.id).where(CategoryModel.nom == nom)

        if exclude_id is not None:
            statement = statement.where(CategoryModel.id != exclude_id)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none() is not None

    async def find_by_id(self, id: int) -> Category:
        model = await self.session.get(CategoryModel, id)

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def update(self, id: int, category: CategoryUpdate) -> Category:
        model = await self.session.get(CategoryModel, id)

        if not model:
            raise NotFoundException

        if category.nom is not None:
            model.nom = category.nom

        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def delete(self, id: int) -> bool:
        model = await self.session.get(CategoryModel, id)

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

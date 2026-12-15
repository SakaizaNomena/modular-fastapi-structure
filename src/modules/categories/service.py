from typing import List

from src.core.exceptions import ConflictException

from .entity import Category
from .repository import CategoryRepository
from .schema import CategoryCreate, CategoryUpdate


class CategoryService:

    def __init__(self, repository: CategoryRepository):
        self.repository = repository

    async def create(self, data: CategoryCreate, user_id: int) -> Category:
        if await self.repository.exists_by_nom(data.nom, user_id):
            raise ConflictException(f"Category '{data.nom}' already exists")

        category = Category(id=None, user_id=user_id, nom=data.nom)
        return await self.repository.create(category)

    async def find_all(self, user_id: int, offset: int = 0, limit: int = 10) -> List[Category]:
        return await self.repository.find_all(user_id, offset, limit)

    async def find_by_id(self, id: int, user_id: int) -> Category:
        return await self.repository.find_by_id(id, user_id)

    async def update(self, id: int, data: CategoryUpdate, user_id: int) -> Category:
        if data.nom is not None and await self.repository.exists_by_nom(
            data.nom, user_id, exclude_id=id
        ):
            raise ConflictException(f"Category '{data.nom}' already exists")

        return await self.repository.update(id, data, user_id)

    async def delete(self, id: int, user_id: int) -> bool:
        if await self.repository.is_in_use(id):
            raise ConflictException("Category is used by stock entries")

        return await self.repository.delete(id, user_id)

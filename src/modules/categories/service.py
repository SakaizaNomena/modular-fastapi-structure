from typing import List

from src.core.exceptions import ConflictException

from .entity import Category
from .repository import CategoryRepository
from .schema import CategoryCreate, CategoryUpdate


class CategoryService:

    def __init__(self, repository: CategoryRepository):
        self.repository = repository

    async def create(self, data: CategoryCreate) -> Category:
        if await self.repository.exists_by_nom(data.nom):
            raise ConflictException(f"Category '{data.nom}' already exists")

        category = Category(id=None, nom=data.nom)
        return await self.repository.create(category)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Category]:
        return await self.repository.find_all(offset, limit)

    async def find_by_id(self, id: int) -> Category:
        return await self.repository.find_by_id(id)

    async def update(self, id: int, data: CategoryUpdate) -> Category:
        if data.nom is not None and await self.repository.exists_by_nom(data.nom, exclude_id=id):
            raise ConflictException(f"Category '{data.nom}' already exists")

        return await self.repository.update(id, data)

    async def delete(self, id: int) -> bool:
        return await self.repository.delete(id)

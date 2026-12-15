from typing import List

from src.core.exceptions import ConflictException

from .entity import Role
from .repository import ADMIN_ROLE_NAME, DEFAULT_ROLE_NAME, RoleRepository
from .schema import RoleCreate, RoleUpdate

PROTECTED_ROLE_NAMES = {DEFAULT_ROLE_NAME, ADMIN_ROLE_NAME}


class RoleService:

    def __init__(self, repository: RoleRepository):
        self.repository = repository

    async def create(self, data: RoleCreate) -> Role:
        if await self.repository.exists_by_nom(data.nom):
            raise ConflictException(f"Role '{data.nom}' already exists")

        role = Role(id=None, nom=data.nom)
        return await self.repository.create(role)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Role]:
        return await self.repository.find_all(offset, limit)

    async def find_by_id(self, id: int) -> Role:
        return await self.repository.find_by_id(id)

    async def update(self, id: int, data: RoleUpdate) -> Role:
        role = await self.repository.find_by_id(id)

        if (
            role.nom in PROTECTED_ROLE_NAMES
            and data.nom is not None
            and data.nom != role.nom
        ):
            raise ConflictException(f"The '{role.nom}' role cannot be renamed")

        if data.nom is not None and await self.repository.exists_by_nom(
            data.nom, exclude_id=id
        ):
            raise ConflictException(f"Role '{data.nom}' already exists")

        return await self.repository.update(id, data)

    async def delete(self, id: int) -> bool:
        role = await self.repository.find_by_id(id)

        if role.nom in PROTECTED_ROLE_NAMES:
            raise ConflictException(f"The '{role.nom}' role cannot be deleted")

        if await self.repository.is_in_use(id):
            raise ConflictException(
                f"The '{role.nom}' role is assigned to users"
            )

        return await self.repository.delete(id)

from src.core.exceptions import BadRequestException, ConflictException

from .entity import Role
from .repository import (
    ADMIN_ROLE_DESCRIPTION,
    ADMIN_ROLE_NAME,
    DEFAULT_ROLE_DESCRIPTION,
    DEFAULT_ROLE_NAME,
    RoleRepository,
)
from .schema import RoleCreate, RoleUpdate


class RoleService:

    def __init__(self, repository: RoleRepository):
        self.repository = repository

    async def find_all(
        self,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Role], int]:
        return await self.repository.find_all(offset, limit)

    async def find_by_id(self, role_id: int) -> Role:
        return await self.repository.find_by_id(role_id)

    async def find_by_name(self, name: str) -> Role:
        return await self.repository.find_by_name(name)

    async def create(self, data: RoleCreate) -> Role:
        name = data.name.strip()

        if not name:
            raise BadRequestException("Role name cannot be empty")

        if await self.repository.exists_by_name(name):
            raise ConflictException(f"Role {name} already exists")

        return await self.repository.create(
            Role(id=None, name=name, description=data.description)
        )

    async def update(self, role_id: int, data: RoleUpdate) -> Role:
        role = await self.repository.find_by_id(role_id)

        if data.name is not None:
            name = data.name.strip()

            if not name:
                raise BadRequestException("Role name cannot be empty")

            if role.name in {DEFAULT_ROLE_NAME, ADMIN_ROLE_NAME}:
                if name != role.name:
                    raise ConflictException("Built-in roles cannot be renamed")

            if await self.repository.exists_by_name(name, exclude_id=role_id):
                raise ConflictException(f"Role {name} already exists")

            role.name = name

        if "description" in data.model_fields_set:
            role.description = data.description

        return await self.repository.update(role)

    async def delete(self, role_id: int) -> bool:
        role = await self.repository.find_by_id(role_id)

        if role.name in {DEFAULT_ROLE_NAME, ADMIN_ROLE_NAME}:
            raise ConflictException("Built-in roles cannot be deleted")

        await self.repository.delete(role_id)

        return True

    async def get_or_create_default(self) -> Role:
        return await self.repository.get_or_create(
            DEFAULT_ROLE_NAME,
            DEFAULT_ROLE_DESCRIPTION,
        )

    async def get_or_create_admin(self) -> Role:
        return await self.repository.get_or_create(
            ADMIN_ROLE_NAME,
            ADMIN_ROLE_DESCRIPTION,
        )

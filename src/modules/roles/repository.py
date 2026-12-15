from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException
from src.modules.users.model import UserModel

from .entity import Role
from .model import RoleModel
from .schema import RoleUpdate

DEFAULT_ROLE_NAME = "user"
ADMIN_ROLE_NAME = "admin"


class RoleRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: RoleModel) -> Role:
        return Role(
            id=model.id,
            nom=model.nom,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, role: Role) -> Role:
        model = RoleModel(nom=role.nom)

        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def find_all(self, offset: int = 0, limit: int = 10) -> List[Role]:
        statement = select(RoleModel).offset(offset).limit(limit)

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def exists_by_nom(self, nom: str, exclude_id: int | None = None) -> bool:
        statement = select(RoleModel.id).where(RoleModel.nom == nom)

        if exclude_id is not None:
            statement = statement.where(RoleModel.id != exclude_id)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none() is not None

    async def is_in_use(self, id: int) -> bool:
        result = await self.session.execute(
            select(UserModel.id).where(UserModel.role_id == id).limit(1)
        )

        return result.scalar_one_or_none() is not None

    async def find_by_nom(self, nom: str) -> Role:
        result = await self.session.execute(
            select(RoleModel).where(RoleModel.nom == nom)
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException(f"Role '{nom}' not found")

        return self._to_entity(model)

    async def find_by_id(self, id: int) -> Role:
        model = await self.session.get(RoleModel, id)

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def update(self, id: int, role: RoleUpdate) -> Role:
        model = await self.session.get(RoleModel, id)

        if not model:
            raise NotFoundException

        if role.nom is not None:
            model.nom = role.nom

        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def delete(self, id: int) -> bool:
        model = await self.session.get(RoleModel, id)

        if not model:
            raise NotFoundException

        await self.session.delete(model)
        await self.session.flush()

        return True

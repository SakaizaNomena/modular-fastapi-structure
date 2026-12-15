from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ConflictException, NotFoundException

from .entity import Role
from .model import RoleModel

DEFAULT_ROLE_NAME = "user"
DEFAULT_ROLE_DESCRIPTION = "Default user role"
ADMIN_ROLE_NAME = "admin"
ADMIN_ROLE_DESCRIPTION = "Administrator role"


class RoleRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: RoleModel) -> Role:
        return Role(
            id=model.id,
            name=model.name,
            description=model.description,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, role: Role) -> Role:
        model = RoleModel(
            name=role.name,
            description=role.description,
        )

        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def find_all(
        self,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[Role], int]:
        total = await self.session.scalar(
            select(func.count()).select_from(RoleModel)
        )
        result = await self.session.execute(
            select(RoleModel)
            .order_by(RoleModel.id)
            .offset(offset)
            .limit(limit)
        )

        return (
            [self._to_entity(model) for model in result.scalars().all()],
            int(total or 0),
        )

    async def find_by_id(self, role_id: int) -> Role:
        model = await self.session.get(RoleModel, role_id)

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_name(self, name: str) -> Role:
        result = await self.session.execute(
            select(RoleModel).where(RoleModel.name == name)
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def exists_by_name(
        self,
        name: str,
        exclude_id: int | None = None,
    ) -> bool:
        statement = select(RoleModel.id).where(RoleModel.name == name)

        if exclude_id is not None:
            statement = statement.where(RoleModel.id != exclude_id)

        return await self.session.scalar(statement) is not None

    async def update(self, role: Role) -> Role:
        model = await self.session.get(RoleModel, role.id)

        if not model:
            raise NotFoundException

        model.name = role.name
        model.description = role.description

        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def delete(self, role_id: int) -> None:
        model = await self.session.get(RoleModel, role_id)

        if not model:
            raise NotFoundException

        try:
            await self.session.delete(model)
            await self.session.flush()
        except IntegrityError as error:
            await self.session.rollback()
            raise ConflictException("Role is assigned to users") from error

    async def get_or_create(
        self,
        name: str,
        description: str | None = None,
    ) -> Role:
        try:
            return await self.find_by_name(name)
        except NotFoundException:
            return await self.create(
                Role(id=None, name=name, description=description)
            )

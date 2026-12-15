from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException
from src.modules.roles.model import RoleModel

from .entity import User
from .model import UserModel


class UserRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: UserModel, role_name: str) -> User:
        return User(
            id=model.id,
            name=model.name,
            email=model.email,
            hashed_password=model.hashed_password,
            role_id=model.role_id,
            role_name=role_name,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, user: User) -> User:
        model = UserModel(
            name=user.name,
            email=user.email,
            hashed_password=user.hashed_password,
            role_id=user.role_id,
        )

        self.session.add(model)
        await self.session.flush()

        return await self.find_by_id(model.id)

    async def update(self, user: User) -> User:
        model = await self.session.get(UserModel, user.id)

        if not model:
            raise NotFoundException

        model.name = user.name
        model.email = user.email
        model.hashed_password = user.hashed_password
        model.role_id = user.role_id

        await self.session.flush()

        return await self.find_by_id(model.id)

    async def exists_by_email(self, email: str) -> bool:
        result = await self.session.execute(
            select(UserModel.id).where(UserModel.email == email)
        )

        return result.scalar_one_or_none() is not None

    async def _find(self, condition) -> User:
        result = await self.session.execute(
            select(UserModel, RoleModel.name)
            .join(RoleModel, UserModel.role_id == RoleModel.id)
            .where(condition)
        )

        row = result.one_or_none()

        if row is None:
            raise NotFoundException

        model, role_name = row

        return self._to_entity(model, role_name)

    async def find_by_id(self, user_id: int) -> User:
        return await self._find(UserModel.id == user_id)

    async def find_by_email(self, email: str) -> User:
        return await self._find(UserModel.email == email)

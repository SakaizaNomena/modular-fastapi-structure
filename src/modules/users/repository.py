from typing import List

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException

from .entity import User
from .model import UserModel
from .schema import UserUpdate


class UserRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: UserModel) -> User:
        return User(
            id=model.id,
            name=model.name,
            email=model.email,
            hashed_password=model.hashed_password,
            role_id=model.role_id,
            image_id=model.image_id,
        )

    async def create(self, user: User) -> User:
        model = UserModel(
            name=user.name,
            email=user.email,
            hashed_password=user.hashed_password,
            role_id=user.role_id,
            image_id=user.image_id,
        )

        self.session.add(model)
        await self.session.flush()

        return self._to_entity(model)

    async def exists(self, user_id: int) -> bool:
        result = await self.session.execute(
            select(UserModel.id).where(UserModel.id == user_id)
        )

        return result.scalar_one_or_none() is not None

    async def exists_by_email(self, email: str, exclude_id: int | None = None) -> bool:
        statement = select(UserModel.id).where(UserModel.email == email)

        if exclude_id is not None:
            statement = statement.where(UserModel.id != exclude_id)

        result = await self.session.execute(statement)

        return result.scalar_one_or_none() is not None

    async def find_by_id(self, user_id: int) -> User | None:
        model = await self.session.get(UserModel, user_id)

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_name(self, name: str, offset: int = 0, limit: int = 10) -> User | None:
        statement = (
            select(UserModel)
            .offset(offset)
            .limit(limit)
            .where(UserModel.name == name)
        )

        result = await self.session.execute(statement)

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_by_email(self, email: str, offset: int = 0, limit: int = 10) -> User | None:
        statement = (
            select(UserModel)
            .offset(offset)
            .limit(limit)
            .where(UserModel.email == email)
        )

        result = await self.session.execute(statement)

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException

        return self._to_entity(model)

    async def find_all(self, skip: int = 0, limit: int = 10) -> List[User]:
        statement = (
            select(UserModel)
            .offset(skip)
            .limit(limit)
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def update_user(self, user_id: int, data: UserUpdate) -> User:
        model = await self.session.get(UserModel, user_id)
        if not model:
            raise NotFoundException

        if data.name is not None:
            model.name = data.name
        if data.email is not None:
            model.email = data.email
        if "image_id" in data.model_fields_set:
            model.image_id = data.image_id

        await self.session.flush()

        return self._to_entity(model)

    async def update_image(self, user_id: int, image_id: int | None) -> User:
        model = await self.session.get(UserModel, user_id)
        if not model:
            raise NotFoundException

        model.image_id = image_id

        await self.session.flush()

        return self._to_entity(model)

    async def delete_user(self, user_id: int) -> bool:
        model = await self.session.get(UserModel, user_id)
        if not model:
            return False

        await self.session.delete(model)
        await self.session.flush()

        return True

    async def find_by_email_or_name(self, name: str, email: str, offset: int = 0, limit: int = 10) -> List[User] | List:
        statement = (
            select(UserModel)
            .offset(offset)
            .limit(limit)
            .where(
                or_(
                    UserModel.name.ilike(f"%{name}%"),
                    UserModel.email.ilike(f"%{email}%")
                )
            )
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def get_count_all_user(self) -> int:
        statement = select(func.count()).select_from(UserModel)

        result = await self.session.execute(statement)

        return result.scalar_one()

    async def find_by_email_and_name(self, name: str, email: str, offset: int = 0, limit: int = 10) -> List[User] | List:
        statement = (
            select(UserModel)
            .offset(offset)
            .limit(limit)
            .where(
                and_(
                    UserModel.name.ilike(f"%{name}%"),
                    UserModel.email.ilike(f"%{email}%")
                )
            )
        )

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

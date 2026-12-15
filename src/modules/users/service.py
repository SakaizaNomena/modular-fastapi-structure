from src.core.exceptions import ConflictException
from src.core.security import hash_password
from src.modules.images.repository import ImageRepository
from src.modules.roles.repository import DEFAULT_ROLE_NAME, RoleRepository

from .entity import User
from .repository import UserRepository
from .schema import UserCreate, UserUpdate


class UserService:

    def __init__(
        self,
        repository: UserRepository,
        role_repository: RoleRepository,
        image_repository: ImageRepository,
    ):
        self.repository = repository
        self.role_repository = role_repository
        self.image_repository = image_repository

    async def create(self, data: UserCreate):
        if await self.repository.exists_by_email(data.email):
            raise ConflictException(f"Email {data.email} already registered")

        role = await self.role_repository.find_by_nom(DEFAULT_ROLE_NAME)

        user = User(
            id=None,
            name=data.name,
            email=data.email,
            hashed_password=hash_password(data.password),
            role_id=role.id,
        )

        return await self.repository.create(user)

    async def find_all_users(self, offset, limit):
        return await self.repository.find_all(offset, limit)

    async def find_user_by_email(self, email):
        return await self.repository.find_by_email(email)

    async def find_user_by_id(self, user_id):
        return await self.repository.find_by_id(user_id)

    async def update_user(self, user_id, data: UserUpdate):
        if data.email is not None and await self.repository.exists_by_email(
            data.email, exclude_id=user_id
        ):
            raise ConflictException(f"Email {data.email} already registered")

        if "image_id" in data.model_fields_set and data.image_id is not None:
            await self.image_repository.find_by_id(data.image_id, user_id)

        return await self.repository.update_user(user_id, data)

    async def update_user_image(self, user_id, image_id):
        if image_id is not None:
            await self.image_repository.find_by_id(image_id, user_id)

        return await self.repository.update_image(user_id, image_id)

    async def delete_users(self, user_id):
        await self.repository.find_by_id(user_id)

        if await self.repository.has_dependencies(user_id):
            raise ConflictException(
                "User has related data and cannot be deleted"
            )

        return await self.repository.delete_user(user_id)

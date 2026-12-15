from src.core.exceptions import ConflictException
from src.core.security import hash_password
from src.modules.roles.service import RoleService

from .entity import User
from .repository import UserRepository
from .schema import UserCreate


class UserService:

    def __init__(
        self,
        repository: UserRepository,
        role_service: RoleService,
    ):
        self.repository = repository
        self.role_service = role_service

    async def create(self, data: UserCreate) -> User:
        if await self.repository.exists_by_email(data.email):
            raise ConflictException(f"Email {data.email} already registered")

        role = await self.role_service.get_or_create_default()
        assert role.id is not None

        user = User(
            id=None,
            name=data.name,
            email=data.email,
            hashed_password=hash_password(data.password),
            role_id=role.id,
            role_name=role.name,
        )

        return await self.repository.create(user)

    async def find_by_id(self, user_id: int) -> User:
        return await self.repository.find_by_id(user_id)

    async def find_by_email(self, email: str) -> User:
        return await self.repository.find_by_email(email)

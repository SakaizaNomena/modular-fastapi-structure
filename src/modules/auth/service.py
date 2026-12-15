from src.core.exceptions import NotFoundException, UnauthorizedException
from src.core.security import create_access_token, verify_password
from src.modules.users.entity import User
from src.modules.users.repository import UserRepository
from src.modules.users.schema import UserCreate
from src.modules.users.service import UserService

from .schema import LoginRequest, RegisterRequest


class AuthService:

    def __init__(
        self,
        user_service: UserService,
        user_repository: UserRepository,
    ):
        self.user_service = user_service
        self.user_repository = user_repository

    async def register(self, data: RegisterRequest) -> User:
        return await self.user_service.create(
            UserCreate(
                name=data.name,
                email=data.email,
                password=data.password,
            )
        )

    async def login(self, data: LoginRequest) -> str:
        try:
            user = await self.user_repository.find_by_email(data.email)
        except NotFoundException:
            raise UnauthorizedException("Invalid email or password")

        if not user.hashed_password or not verify_password(
            data.password, user.hashed_password
        ):
            raise UnauthorizedException("Invalid email or password")

        return create_access_token(user.id)

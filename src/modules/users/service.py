from src.core.exceptions import ConflictException

from .entity import User
from .repository import UserRepository
from .schema import UserCreate


class UserService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

    async def create(self, data: UserCreate):
        if await self.repository.exists_by_email(data.email):
            raise ConflictException(f"Email {data.email} already registered")

        user = User(
            id=None,
            name=data.name,
            email=data.email
        )

        return await self.repository.create(user)

    async def find_all_users(self, offset, limit):
        return await self.repository.find_all(offset, limit)

    async def find_all_users_by_mail(self, email, offset: int = 0, limit: int = 10):
        return await self.repository.find_by_email(email, offset, limit)

    async def find_user_by_id(self, user_id):
        return await self.repository.find_by_id(user_id)

    async def update_user(self, user_id, name, email):
        if email is not None and await self.repository.exists_by_email(email, exclude_id=user_id):
            raise ConflictException(f"Email {email} already registered")

        return await self.repository.update_user(user_id, name, email)

    async def get_count(self):
        return await self.repository.get_count_all_user()

    async def delete_users(self, user_id):
        return await self.repository.delete_user(user_id)

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db
from src.modules.roles.repository import RoleRepository
from src.modules.roles.service import RoleService

from .repository import UserRepository
from .service import UserService


def user_service(session: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(
        UserRepository(session),
        RoleService(RoleRepository(session)),
    )

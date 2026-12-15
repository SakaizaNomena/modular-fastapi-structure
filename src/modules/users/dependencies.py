from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db
from src.modules.images.repository import ImageRepository
from src.modules.roles.repository import RoleRepository

from .repository import UserRepository
from .service import UserService


def user_service(
    session: AsyncSession = Depends(get_db)
):
    return UserService(
        UserRepository(session),
        RoleRepository(session),
        ImageRepository(session),
    )

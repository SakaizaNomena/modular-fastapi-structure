from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db

from .repository import RoleRepository
from .service import RoleService


def role_service(
    session: AsyncSession = Depends(get_db)
):
    repository = RoleRepository(session)

    return RoleService(repository)

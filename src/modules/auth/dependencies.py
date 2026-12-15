from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import (
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)
from src.core.security import decode_access_token
from src.database.session import get_db
from src.modules.images.repository import ImageRepository
from src.modules.roles.repository import ADMIN_ROLE_NAME, RoleRepository
from src.modules.users.entity import User
from src.modules.users.repository import UserRepository
from src.modules.users.service import UserService

from .service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


def auth_service(
    session: AsyncSession = Depends(get_db)
) -> AuthService:
    repository = UserRepository(session)

    return AuthService(
        UserService(
            repository,
            RoleRepository(session),
            ImageRepository(session),
        ),
        repository,
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise UnauthorizedException("Not authenticated")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except Exception:
        raise UnauthorizedException("Invalid or expired token")

    try:
        return await UserRepository(session).find_by_id(user_id)
    except NotFoundException:
        raise UnauthorizedException("User not found")


async def get_current_admin(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> User:
    try:
        role = await RoleRepository(session).find_by_id(current_user.role_id)
    except NotFoundException:
        raise ForbiddenException("Admin only")

    if role.nom != ADMIN_ROLE_NAME:
        raise ForbiddenException("Admin only")

    return current_user

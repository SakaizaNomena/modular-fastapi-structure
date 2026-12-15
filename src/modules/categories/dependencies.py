from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db

from .repository import CategoryRepository
from .service import CategoryService


def category_service(
    session: AsyncSession = Depends(get_db)
):
    repository = CategoryRepository(session)

    return CategoryService(repository)

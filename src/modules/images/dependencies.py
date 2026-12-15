from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db

from .repository import ImageRepository
from .service import ImageService


def image_service(
    session: AsyncSession = Depends(get_db)
):
    return ImageService(ImageRepository(session))

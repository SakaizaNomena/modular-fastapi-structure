from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db
from src.modules.images.repository import ImageRepository

from .repository import ProductRepository
from .service import ProductService


def product_service(
    session: AsyncSession = Depends(get_db)
):
    return ProductService(
        ProductRepository(session),
        ImageRepository(session),
    )

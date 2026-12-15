from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db
from src.modules.categories.repository import CategoryRepository
from src.modules.products.repository import ProductRepository

from .repository import StockRepository
from .service import StockService


def stock_service(
    session: AsyncSession = Depends(get_db)
):
    return StockService(
        StockRepository(session),
        CategoryRepository(session),
        ProductRepository(session),
    )

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db


from .repository import StockRepository
from .service import StockService


def stock_service(
    session: AsyncSession = Depends(get_db)
):
    repository = StockRepository(session)

    return StockService(repository)


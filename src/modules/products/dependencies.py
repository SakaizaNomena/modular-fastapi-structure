from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.session import get_db

from .repository import ProductRepository
from .service import ProductService

def product_service(
    session: AsyncSession = Depends(get_db)
):
    repository = ProductRepository(session)
    return ProductService(repository) 



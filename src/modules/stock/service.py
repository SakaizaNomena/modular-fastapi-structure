from .schema import StockUpdate, StockResponse, StockCreate
from typing import List
from .repository import StockRepository
class StockService:
    def __init__(self, repository: StockRepository):
        self.repository = repository


    async def create(
        self, 
        stock: StockCreate
    ) -> StockResponse:
        return await self.repository.create(stock)
    

    async def find_all(
        self, 
        offset: int, 
        limit: int
    ) -> List[StockResponse]:
        return await self.repository.find_all(offset, limit)
    

    async def find_by_id(
        self, 
        id: int
    ) -> StockResponse:
        return await self.repository.find_by_id(id)

    async def find_by_categorie(
        self, 
        categorie: str
    ) -> List[StockResponse]:
        return await self.repository.find_by_categorie(categorie)


    async def update(
        self, 
        id: int,
        stock: StockUpdate
    ) -> StockResponse:
        return await self.repository.update(id, stock)


    async def delete(
        self, 
        id: int
    ) -> bool:
        return await self.repository.delete(id)
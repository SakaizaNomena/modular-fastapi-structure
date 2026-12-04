from .schema import StockUpdate, StockResponse, StockCreate
from typing import List
class StockService:
    def __init__(self, repository):
        self.repository = repository


    async def create(self, stock: StockCreate) -> StockResponse:
        pass

    async def find_all(self, offset: int, limit: int) -> List[StockResponse]:
        pass

    async def find_by_id(self, id: int) -> StockResponse:
        pass

    async def find_by_categorie(self, categorie: str) -> List[StockResponse]:
        pass


    async def update(self, stock: StockUpdate) -> StockResponse:
        pass


    async def delete(self, id: int) -> bool:
        pass
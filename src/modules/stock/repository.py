from sqlalchemy.ext.asyncio import AsyncSession

from .entity import Stock
from .model import StockModel

class StockRepository:
    def __init__(self, session):
        self.session = session

    async def create(
        self,
        stock: Stock
    ):
        model = StockModel(
            name = stock.name,
            count = stock.count,
            categorie = stock.categorie
        )

        self.session.add(model)
        await self.session.flush()


    async def find_all():
        pass


    async def find_by_id():
        pass


    async def find_by_categorie():
        pass


    async def update():
        pass 


    async def delete():
        pass
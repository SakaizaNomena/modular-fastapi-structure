from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_, func
from typing import List
from src.core.exceptions import NotFoundException
from .schema import StockUpdate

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

        return Stock(
            id=model.id,
            name=model.name,
            count=model.count,
            categorie=model.categorie
        )


    async def find_all(self, offset, limit) -> List[Stock]:
        statement = select(StockModel).offset(offset).limit(limit)

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [
            Stock(id=s.id, name=s.name, count=s.count, categorie=s.categorie)
            for s in models
        ]


    async def find_by_id(self, id: int) -> Stock:
        statement = select(Stock).where(Stock.id == id)

        result    = await self.session.execute(statement)

        model     = result.scalar_one_or_none()

        if model is None:
            raise NotFoundException

        return Stock(
            id= model.id,
            name= model.name,
            count= model.count,
            categorie=model.categorie
        )


    async def find_by_categorie(self, categorie: str) -> List[Stock]:
        statement = select(StockModel).where(StockModel.categorie == categorie)

        result    = await self.session.execute(statement)

        models   = result.scalars()

        return [
            Stock(id = s.id, name = s.name, count = s.count, categorie= s.categorie)
            for s in models
        ]
    

    async def update(
        self,
        id: int,
        stock: StockUpdate
    ) -> Stock:
        statement = select(StockModel).where(StockModel.id == id)

        result    = self.session.execute(statement)

        models    = result.scalar_one_or_none()

        if not models:
            raise NotFoundException


        models.name = stock.name
        models.count = stock.count
        models.categorie = stock.categorie

        await self.session.flush()

        return Stock(
            id=models.id,
            name=models.name,
            count=models.count,
            categorie=models.categorie
        )


    async def delete(self, id) -> bool:
        statement = select(StockModel).where(StockModel.id == id)

        result    = await self.session.execute(statement)

        model     = result.scalar_one_or_none()

        if not model:
            raise NotFoundException


        await self.session.delete()
        self.session.flus()

        return True
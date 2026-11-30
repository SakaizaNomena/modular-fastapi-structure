from .repository import ProductRepository
from .schema import ProductCreate, ProductUpdate
from .entity import Product
from typing import List
class ProductService:

    def __init__(self, repository: ProductRepository):
        self.repository = repository

    async def create(self, data: ProductCreate) -> Product:

        product = Product(
            id=None,
            name=data.name,
            price=data.price
        )

        return await self.repository.create(product)

    async def update(
            self, 
            id: int, 
            product: ProductUpdate
        )-> Product:
        return await self.repository.update(id, product) 

    
    async def delete(
            self, 
            id: int
        ) -> bool:
        return await self.repository.delete(id)


    async def find_by_id(
            self, 
            id: int
        ) -> Product:
        return await self.repository.find_by_id(id)


    async def find_by_name(
            self, 
            name: str
        ) -> List[Product]:
        return await self.repository.find_by_name(name)
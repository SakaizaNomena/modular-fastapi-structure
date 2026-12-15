from typing import List

from fastapi import APIRouter, Depends

from .dependencies import stock_service
from .schema import StockCreate, StockResponse, StockUpdate
from .service import StockService

router = APIRouter(
    tags=["stocks"],
    prefix="/stocks"
)


@router.post("/", response_model=StockResponse)
async def create_stock(
    data: StockCreate,
    service: StockService = Depends(stock_service)
):
    return await service.create(data)


@router.get("/", response_model=List[StockResponse])
async def find_all_stock(
    offset: int = 0,
    limit: int = 10,
    service: StockService = Depends(stock_service)
):
    return await service.find_all(offset, limit)


@router.get("/category", response_model=List[StockResponse])
async def find_by_category(
    category_id: int,
    service: StockService = Depends(stock_service)
):
    return await service.find_by_category(category_id)


@router.get("/{id}", response_model=StockResponse)
async def find_by_id(
    id: int,
    service: StockService = Depends(stock_service)
):
    return await service.find_by_id(id)


@router.put("/{id}", response_model=StockResponse)
async def update(
    id: int,
    data: StockUpdate,
    service: StockService = Depends(stock_service)
):
    return await service.update(id, data)


@router.delete("/{id}", response_model=bool)
async def delete(
    id: int,
    service: StockService = Depends(stock_service)
):
    return await service.delete(id)

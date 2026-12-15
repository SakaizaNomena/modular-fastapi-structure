from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_user
from src.modules.users.entity import User

from .dependencies import stock_service
from .schema import StockCreate, StockResponse, StockUpdate
from .service import StockService

router = APIRouter(
    tags=["stocks"],
    prefix="/stocks",
    dependencies=[Depends(get_current_user)]
)


@router.post("/", response_model=StockResponse)
async def create_stock(
    data: StockCreate,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.create(data, current_user.id)


@router.get("/", response_model=List[StockResponse])
async def find_all_stock(
    offset: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.find_all(current_user.id, offset, limit)


@router.get("/category", response_model=List[StockResponse])
async def find_by_category(
    category_id: int,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.find_by_category(category_id, current_user.id)


@router.get("/{id}", response_model=StockResponse)
async def find_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.find_by_id(id, current_user.id)


@router.put("/{id}", response_model=StockResponse)
async def update(
    id: int,
    data: StockUpdate,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.update(id, data, current_user.id)


@router.delete("/{id}", response_model=bool)
async def delete(
    id: int,
    current_user: User = Depends(get_current_user),
    service: StockService = Depends(stock_service)
):
    return await service.delete(id, current_user.id)

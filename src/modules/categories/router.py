from typing import List

from fastapi import APIRouter, Depends

from .dependencies import category_service
from .schema import CategoryCreate, CategoryResponse, CategoryUpdate
from .service import CategoryService

router = APIRouter(
    prefix="/categories",
    tags=["Categories"]
)


@router.post("/", response_model=CategoryResponse)
async def create_category(
    data: CategoryCreate,
    service: CategoryService = Depends(category_service)
):
    return await service.create(data)


@router.get("/", response_model=List[CategoryResponse])
async def find_all_category(
    offset: int = 0,
    limit: int = 10,
    service: CategoryService = Depends(category_service)
):
    return await service.find_all(offset, limit)


@router.get("/{id}", response_model=CategoryResponse)
async def find_category_by_id(
    id: int,
    service: CategoryService = Depends(category_service)
):
    return await service.find_by_id(id)


@router.put("/{id}", response_model=CategoryResponse)
async def update_category(
    id: int,
    data: CategoryUpdate,
    service: CategoryService = Depends(category_service)
):
    return await service.update(id, data)


@router.delete("/{id}", response_model=bool)
async def delete_category(
    id: int,
    service: CategoryService = Depends(category_service)
):
    return await service.delete(id)

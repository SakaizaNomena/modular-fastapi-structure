from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_user
from src.modules.users.entity import User

from .dependencies import category_service
from .schema import CategoryCreate, CategoryResponse, CategoryUpdate
from .service import CategoryService

router = APIRouter(
    prefix="/categories",
    tags=["Categories"],
    dependencies=[Depends(get_current_user)]
)


@router.post("/", response_model=CategoryResponse)
async def create_category(
    data: CategoryCreate,
    current_user: User = Depends(get_current_user),
    service: CategoryService = Depends(category_service)
):
    return await service.create(data, current_user.id)


@router.get("/", response_model=List[CategoryResponse])
async def find_all_category(
    offset: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    service: CategoryService = Depends(category_service)
):
    return await service.find_all(current_user.id, offset, limit)


@router.get("/{id}", response_model=CategoryResponse)
async def find_category_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    service: CategoryService = Depends(category_service)
):
    return await service.find_by_id(id, current_user.id)


@router.put("/{id}", response_model=CategoryResponse)
async def update_category(
    id: int,
    data: CategoryUpdate,
    current_user: User = Depends(get_current_user),
    service: CategoryService = Depends(category_service)
):
    return await service.update(id, data, current_user.id)


@router.delete("/{id}", response_model=bool)
async def delete_category(
    id: int,
    current_user: User = Depends(get_current_user),
    service: CategoryService = Depends(category_service)
):
    return await service.delete(id, current_user.id)

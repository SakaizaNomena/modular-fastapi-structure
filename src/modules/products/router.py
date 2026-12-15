from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_user
from src.modules.users.entity import User

from .dependencies import product_service
from .schema import ProductCreate, ProductResponse, ProductUpdate
from .service import ProductService

router = APIRouter(
    prefix="/products",
    tags=["Products"],
    dependencies=[Depends(get_current_user)]
)


@router.post("/", response_model=ProductResponse)
async def create_product(
    data: ProductCreate,
    current_user: User = Depends(get_current_user),
    service: ProductService = Depends(product_service)
):
    return await service.create(data, current_user.id)


@router.get("/name", response_model=List[ProductResponse])
async def find_product_by_name(
    name: str,
    current_user: User = Depends(get_current_user),
    service: ProductService = Depends(product_service)
):
    return await service.find_by_name(name, current_user.id)


@router.get("/{id}", response_model=ProductResponse)
async def find_product_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    service: ProductService = Depends(product_service)
):
    return await service.find_by_id(id, current_user.id)


@router.put("/{id}", response_model=ProductResponse)
async def update_product(
    id: int,
    product: ProductUpdate,
    current_user: User = Depends(get_current_user),
    service: ProductService = Depends(product_service)
):
    return await service.update(id, product, current_user.id)


@router.delete("/{id}", response_model=bool)
async def delete_product(
    id: int,
    current_user: User = Depends(get_current_user),
    service: ProductService = Depends(product_service)
):
    return await service.delete(id, current_user.id)

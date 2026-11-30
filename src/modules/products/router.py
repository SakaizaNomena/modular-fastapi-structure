from fastapi import APIRouter, Depends
from .service import ProductService
from .schema import ProductCreate,ProductResponse, ProductUpdate
from .dependencies import product_service
from typing import List

router = APIRouter(
    prefix="/products",
    tags=["Products"]
)

@router.post("/", response_model=ProductResponse)
async def get_all_product(
    data: ProductCreate,
    service: ProductService = Depends(product_service)
):
    return service.create(data)


@router.get("/{id}", response_model=ProductResponse)
async def find_product_by_id(
    id: int,
    service: ProductService = Depends(product_service)
):
    return service.find_by_id(id)


@router.get("/name", response_model=List[ProductResponse])
async def find_product_by_name(
    name: str,
    service: ProductService = Depends(product_service)
):
    return service.find_by_name(name)



@router.put("/", response_model=ProductResponse)
async def update_product(
    id: int,
    product: ProductUpdate,
    service: ProductService = Depends(product_service)
):
    service.update(id, product)





from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_admin

from .dependencies import role_service
from .schema import RoleCreate, RoleResponse, RoleUpdate
from .service import RoleService

router = APIRouter(
    prefix="/roles",
    tags=["Roles"],
    dependencies=[Depends(get_current_admin)]
)


@router.post("/", response_model=RoleResponse)
async def create_role(
    data: RoleCreate,
    service: RoleService = Depends(role_service)
):
    return await service.create(data)


@router.get("/", response_model=List[RoleResponse])
async def find_all_role(
    offset: int = 0,
    limit: int = 10,
    service: RoleService = Depends(role_service)
):
    return await service.find_all(offset, limit)


@router.get("/{id}", response_model=RoleResponse)
async def find_role_by_id(
    id: int,
    service: RoleService = Depends(role_service)
):
    return await service.find_by_id(id)


@router.put("/{id}", response_model=RoleResponse)
async def update_role(
    id: int,
    data: RoleUpdate,
    service: RoleService = Depends(role_service)
):
    return await service.update(id, data)


@router.delete("/{id}", response_model=bool)
async def delete_role(
    id: int,
    service: RoleService = Depends(role_service)
):
    return await service.delete(id)

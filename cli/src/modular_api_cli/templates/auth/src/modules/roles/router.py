from fastapi import APIRouter, Depends, Query

from src.modules.auth.dependencies import require_admin

from .dependencies import role_service
from .schema import RoleCreate, RolePage, RoleResponse, RoleUpdate
from .service import RoleService

router = APIRouter(
    prefix="/roles",
    tags=["Roles"],
    dependencies=[Depends(require_admin)],
)


@router.post("/", response_model=RoleResponse)
async def create_role(
    data: RoleCreate,
    service: RoleService = Depends(role_service),
):
    return await service.create(data)


@router.get("/", response_model=RolePage)
async def find_roles(
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    service: RoleService = Depends(role_service),
):
    items, total = await service.find_all(offset=offset, limit=limit)

    return RolePage(
        items=items,
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{role_id}", response_model=RoleResponse)
async def find_role_by_id(
    role_id: int,
    service: RoleService = Depends(role_service),
):
    return await service.find_by_id(role_id)


@router.put("/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: int,
    data: RoleUpdate,
    service: RoleService = Depends(role_service),
):
    return await service.update(role_id, data)


@router.delete("/{role_id}", response_model=bool)
async def delete_role(
    role_id: int,
    service: RoleService = Depends(role_service),
):
    return await service.delete(role_id)

from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_admin, get_current_user
from src.modules.users.entity import User

from .dependencies import user_service
from .schema import UserCreate, UserImageUpdate, UserResponse, UserUpdate
from .service import UserService

router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(get_current_user)]
)


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.update_user(
        user_id=current_user.id,
        data=data
    )


@router.put("/me/image", response_model=UserResponse)
async def update_current_user_image(
    data: UserImageUpdate,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.update_user_image(
        user_id=current_user.id,
        image_id=data.image_id
    )


@router.post(
    "/",
    response_model=UserResponse,
    dependencies=[Depends(get_current_admin)]
)
async def create_user(
    data: UserCreate,
    service: UserService = Depends(user_service)
):
    return await service.create(data)


@router.get(
    "/",
    response_model=List[UserResponse],
    dependencies=[Depends(get_current_admin)]
)
async def get_all_users(
    offset: int = 0,
    limit: int = 10,
    service: UserService = Depends(user_service)
):
    return await service.find_all_users(offset, limit)


@router.get(
    "/email",
    response_model=UserResponse,
    dependencies=[Depends(get_current_admin)]
)
async def get_user_by_email(
    email: str = "",
    service: UserService = Depends(user_service)
):
    return await service.find_user_by_email(email)


@router.get(
    "/{id}",
    response_model=UserResponse,
    dependencies=[Depends(get_current_admin)]
)
async def get_user_by_id(
    id: int,
    service: UserService = Depends(user_service)
):
    return await service.find_user_by_id(id)


@router.put(
    "/{id}",
    response_model=UserResponse,
    dependencies=[Depends(get_current_admin)]
)
async def update_user(
    id: int,
    data: UserUpdate,
    service: UserService = Depends(user_service)
):
    return await service.update_user(
        user_id=id,
        data=data
    )


@router.delete(
    "/{id}",
    response_model=bool,
    dependencies=[Depends(get_current_admin)]
)
async def delete_user(
    id: int,
    service: UserService = Depends(user_service)
):
    return await service.delete_users(id)

from typing import List

from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_user
from src.modules.users.entity import User

from .dependencies import user_service
from .schema import UserCreate, UserImageUpdate, UserResponse, UserUpdate
from .service import UserService

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.post("/", response_model=UserResponse)
async def create_user(
    data: UserCreate,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.create(data)


@router.get("/", response_model=List[UserResponse])
async def get_all_users(
    offset: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.find_all_users(offset, limit)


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


@router.get("/email", response_model=UserResponse)
async def get_user_by_email(
    email: str = "",
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.find_all_users_by_mail(email)


@router.get("/{id}", response_model=UserResponse)
async def get_user_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.find_user_by_id(id)


@router.put("/{id}", response_model=UserResponse)
async def update_user(
    id: int,
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.update_user(
        user_id=id,
        data=data
    )


@router.delete("/{id}", response_model=bool)
async def delete_user(
    id: int,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(user_service)
):
    return await service.delete_users(id)

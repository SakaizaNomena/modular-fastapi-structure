from fastapi import APIRouter, Depends

from src.modules.users.entity import User
from src.modules.users.schema import UserResponse

from .dependencies import auth_service, get_current_user
from .schema import LoginRequest, RegisterRequest, TokenResponse
from .service import AuthService

router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)


@router.post("/register", response_model=UserResponse)
async def register(
    data: RegisterRequest,
    service: AuthService = Depends(auth_service),
):
    return await service.register(data)


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    service: AuthService = Depends(auth_service),
):
    token = await service.login(data)

    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: User = Depends(get_current_user),
):
    return current_user

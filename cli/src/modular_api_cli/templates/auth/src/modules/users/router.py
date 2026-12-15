from fastapi import APIRouter, Depends

from src.modules.auth.dependencies import get_current_user

from .entity import User
from .schema import UserResponse

router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
):
    return current_user

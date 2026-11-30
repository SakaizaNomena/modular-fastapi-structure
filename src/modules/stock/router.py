from fastapi import APIRouter

router = APIRouter(
    tags=["stocks"],
    prefix="/stocks"
)


@router.get("/")
async def find_all_stock():
    pass

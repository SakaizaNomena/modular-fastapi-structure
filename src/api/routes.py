from fastapi import APIRouter

from src.modules.users.router import router as users_router
from src.modules.auth.router import router as auth_router
from src.modules.roles.router import router as roles_router
from src.modules.images.router import router as images_router
from src.modules.products.router import router as products_router
from src.modules.categories.router import router as categories_router
from src.modules.stock.router import router as stock_router


api_router = APIRouter()

api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(roles_router)
api_router.include_router(images_router)
api_router.include_router(products_router)
api_router.include_router(categories_router)
api_router.include_router(stock_router)
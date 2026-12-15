from typing import List

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse

from src.modules.auth.dependencies import get_current_user
from src.modules.users.entity import User

from .dependencies import image_service
from .schema import ImageResponse
from .service import ImageService

router = APIRouter(
    prefix="/images",
    tags=["Images"],
    dependencies=[Depends(get_current_user)]
)


@router.post("/", response_model=ImageResponse)
async def upload_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    service: ImageService = Depends(image_service)
):
    return await service.create(file, current_user.id)


@router.get("/", response_model=List[ImageResponse])
async def find_all_images(
    offset: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    service: ImageService = Depends(image_service)
):
    return await service.find_all(offset, limit, current_user.id)


@router.get("/{id}", response_model=ImageResponse)
async def find_image_by_id(
    id: int,
    current_user: User = Depends(get_current_user),
    service: ImageService = Depends(image_service)
):
    return await service.find_by_id(id, current_user.id)


@router.get("/{id}/file", response_class=FileResponse)
async def get_image_file(
    id: int,
    current_user: User = Depends(get_current_user),
    service: ImageService = Depends(image_service)
):
    image, path = await service.get_file(id, current_user.id)

    return FileResponse(
        path,
        media_type=image.content_type,
        filename=image.original_name,
    )


@router.delete("/{id}", response_model=bool)
async def delete_image(
    id: int,
    current_user: User = Depends(get_current_user),
    service: ImageService = Depends(image_service)
):
    return await service.delete(id, current_user.id)

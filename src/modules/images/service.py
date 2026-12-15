import asyncio
import re
from pathlib import Path
from typing import List, Tuple
from uuid import uuid4

from fastapi import UploadFile

from src.core.config import settings
from src.core.exceptions import (
    BadRequestException,
    NotFoundException,
    PayloadTooLargeException,
)

from .entity import Image
from .repository import ImageRepository


class ImageService:

    def __init__(self, repository: ImageRepository, upload_dir: str | None = None):
        self.repository = repository
        self.upload_dir = Path(upload_dir or settings.UPLOAD_DIR)

    @staticmethod
    def _write(source, destination: Path, max_size: int) -> int:
        source.seek(0)
        total = 0

        with destination.open("wb") as target:
            while True:
                chunk = source.read(1024 * 1024)

                if not chunk:
                    break

                total += len(chunk)

                if total > max_size:
                    raise PayloadTooLargeException(
                        f"Image exceeds the {max_size} bytes limit"
                    )

                target.write(chunk)

        return total

    async def create(self, upload: UploadFile, user_id: int) -> Image:
        content_type = upload.content_type or ""

        if not content_type.startswith("image/"):
            raise BadRequestException("Only image files are allowed")

        original_name = Path(upload.filename or "image").name
        suffix = Path(original_name).suffix.lower()

        if not re.fullmatch(r"\.[a-z0-9]{1,10}", suffix):
            suffix = ""

        filename = f"{uuid4().hex}{suffix}"

        await asyncio.to_thread(self.upload_dir.mkdir, parents=True, exist_ok=True)
        path = self.upload_dir / filename

        try:
            size = await asyncio.to_thread(
                self._write, upload.file, path, settings.MAX_UPLOAD_SIZE
            )
        except Exception:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise

        image = Image(
            id=None,
            filename=filename,
            original_name=original_name,
            content_type=content_type,
            size=size,
            user_id=user_id,
        )

        try:
            return await self.repository.create(image)
        except Exception:
            await asyncio.to_thread(path.unlink, missing_ok=True)
            raise

    async def find_all(
        self,
        offset: int = 0,
        limit: int = 10,
        user_id: int | None = None,
    ) -> List[Image]:
        return await self.repository.find_all(offset, limit, user_id)

    async def find_by_id(self, id: int, user_id: int) -> Image:
        return await self.repository.find_by_id(id, user_id)

    async def get_file(self, id: int, user_id: int) -> Tuple[Image, Path]:
        image = await self.repository.find_by_id(id, user_id)
        path = self.upload_dir / image.filename

        if not path.is_file():
            raise NotFoundException("Image file not found")

        return image, path

    async def delete(self, id: int, user_id: int) -> bool:
        image = await self.repository.find_by_id(id, user_id)

        await self.repository.delete(id, user_id)
        await asyncio.to_thread(
            (self.upload_dir / image.filename).unlink,
            missing_ok=True,
        )

        return True

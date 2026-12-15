from typing import List

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import NotFoundException
from src.modules.products.model import ProductModel
from src.modules.users.model import UserModel

from .entity import Image
from .model import ImageModel


class ImageRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _to_entity(model: ImageModel) -> Image:
        return Image(
            id=model.id,
            filename=model.filename,
            original_name=model.original_name,
            content_type=model.content_type,
            size=model.size,
            user_id=model.user_id,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )

    async def create(self, image: Image) -> Image:
        model = ImageModel(
            filename=image.filename,
            original_name=image.original_name,
            content_type=image.content_type,
            size=image.size,
            user_id=image.user_id,
        )

        self.session.add(model)
        await self.session.flush()
        await self.session.refresh(model)

        return self._to_entity(model)

    async def find_all(
        self,
        offset: int = 0,
        limit: int = 10,
        user_id: int | None = None,
    ) -> List[Image]:
        statement = select(ImageModel)

        if user_id is not None:
            statement = statement.where(ImageModel.user_id == user_id)

        statement = statement.offset(offset).limit(limit)

        result = await self.session.execute(statement)
        models = result.scalars().all()

        return [self._to_entity(model) for model in models]

    async def find_by_id(self, id: int, user_id: int) -> Image:
        result = await self.session.execute(
            select(ImageModel).where(
                ImageModel.id == id,
                ImageModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException("Image not found")

        return self._to_entity(model)

    async def delete(self, id: int, user_id: int) -> bool:
        result = await self.session.execute(
            select(ImageModel).where(
                ImageModel.id == id,
                ImageModel.user_id == user_id,
            )
        )

        model = result.scalar_one_or_none()

        if not model:
            raise NotFoundException("Image not found")

        await self.session.execute(
            update(UserModel)
            .where(UserModel.image_id == id)
            .values(image_id=None)
        )
        await self.session.execute(
            update(ProductModel)
            .where(ProductModel.image_id == id)
            .values(image_id=None)
        )

        await self.session.delete(model)
        await self.session.flush()

        return True

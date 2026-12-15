import asyncio

from src.database.session import SessionLocal

from .repository import RoleRepository
from .service import RoleService


async def seed_default_role() -> None:
    async with SessionLocal() as session:
        await RoleService(RoleRepository(session)).get_or_create_default()
        await session.commit()


if __name__ == "__main__":
    asyncio.run(seed_default_role())

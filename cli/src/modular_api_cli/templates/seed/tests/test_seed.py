import asyncio

from sqlalchemy import String, func, select
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.database.seed import seed_database


class SeedBase(DeclarativeBase):
    pass


class SeedItem(SeedBase):
    __tablename__ = "seed_test_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    quantity: Mapped[int] = mapped_column(default=0)


def test_seed_database_is_idempotent():
    async def run():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")

        async with engine.begin() as connection:
            await connection.run_sync(SeedBase.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            first = await seed_database(
                session,
                metadata=SeedBase.metadata,
            )
            await session.commit()
            second = await seed_database(
                session,
                metadata=SeedBase.metadata,
            )
            await session.commit()
            result = await session.execute(
                select(func.count()).select_from(SeedItem)
            )
            count = result.scalar_one()

        await engine.dispose()
        return first, second, count

    first, second, count = asyncio.run(run())

    assert first == {"seed_test_items": 1}
    assert second == {"seed_test_items": 0}
    assert count == 1


def test_seed_database_can_create_multiple_rows():
    async def run():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")

        async with engine.begin() as connection:
            await connection.run_sync(SeedBase.metadata.create_all)

        session_factory = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )

        async with session_factory() as session:
            created = await seed_database(
                session,
                rows=2,
                metadata=SeedBase.metadata,
            )
            await session.commit()
            result = await session.execute(select(SeedItem.name))
            names = list(result.scalars())

        await engine.dispose()
        return created, names

    created, names = asyncio.run(run())

    assert created == {"seed_test_items": 2}
    assert len(names) == 2
    assert len(set(names)) == 2
    assert all(len(name) <= 50 for name in names)

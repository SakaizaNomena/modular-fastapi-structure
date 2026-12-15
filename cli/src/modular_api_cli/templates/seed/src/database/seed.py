import asyncio
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    MetaData,
    Numeric,
    String,
    Time,
    Uuid,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.base import Base
from src.database.models import _import_models
from src.database.session import SessionLocal


def _value_for_column(column: Any, index: int, table_name: str) -> Any:
    name = column.name.lower()
    unique_suffix = uuid4().hex[:8] if column.unique else str(index)

    if name == "email" or name.endswith("_email"):
        return f"{table_name}_{unique_suffix}@example.com"

    column_type = column.type

    if isinstance(column_type, Boolean):
        return True
    if isinstance(column_type, DateTime):
        return datetime.now(timezone.utc)
    if isinstance(column_type, Date):
        return date.today()
    if isinstance(column_type, Time):
        return time(12, 0)
    if isinstance(column_type, Integer):
        return index
    if isinstance(column_type, Numeric):
        return Decimal("19.99")
    if isinstance(column_type, Float):
        return 10.5
    if isinstance(column_type, JSON):
        return {"seed": True, "index": index}
    if isinstance(column_type, Uuid):
        return uuid4()
    if isinstance(column_type, String):
        value = f"seed_{table_name}_{column.name}_{unique_suffix}"
        length = getattr(column_type, "length", None)
        return value[:length] if length is not None else value

    return f"seed_{table_name}_{index}"


async def _first_parent_value(
    session: AsyncSession,
    column: Any,
) -> Any:
    foreign_key = next(iter(column.foreign_keys), None)
    if foreign_key is None:
        return None

    result = await session.execute(select(foreign_key.column).limit(1))
    return result.scalar_one_or_none()


async def seed_database(
    session: AsyncSession,
    *,
    rows: int = 1,
    metadata: MetaData | None = None,
) -> dict[str, int]:
    if rows < 1:
        raise ValueError("rows must be at least 1")

    if metadata is None:
        _import_models()
        metadata = Base.metadata

    created: dict[str, int] = {}

    for table in metadata.sorted_tables:
        first_column = next(iter(table.columns))
        existing = await session.execute(select(first_column).limit(1))

        if existing.first() is not None:
            created[table.name] = 0
            continue

        inserted = 0
        skip_table = False

        for index in range(1, rows + 1):
            values: dict[str, Any] = {}

            for column in table.columns:
                if column.primary_key and not column.foreign_keys:
                    continue
                if column.default is not None or column.server_default is not None:
                    continue

                if column.foreign_keys:
                    parent_value = await _first_parent_value(session, column)
                    if parent_value is None:
                        if column.nullable:
                            continue
                        skip_table = True
                        break
                    values[column.name] = parent_value
                    continue

                if column.nullable:
                    continue

                values[column.name] = _value_for_column(
                    column,
                    index,
                    table.name,
                )

            if skip_table:
                break

            statement = (
                table.insert().values(**values) if values else table.insert()
            )
            await session.execute(statement)
            inserted += 1

        created[table.name] = inserted

    return created


async def run_seed(rows: int = 1) -> dict[str, int]:
    async with SessionLocal() as session:
        created = await seed_database(session, rows=rows)
        await session.commit()

    return created


async def _main() -> dict[str, int]:
    from src.database.migrations import run_migrations

    await asyncio.to_thread(run_migrations)
    return await run_seed()


def main() -> None:
    created = asyncio.run(_main())

    for table_name, count in created.items():
        print(f"{table_name}: {count}")

    print("Seed complete.")


if __name__ == "__main__":
    main()

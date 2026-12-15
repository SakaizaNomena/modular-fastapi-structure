import asyncio
import os
import sys

from src.core.exceptions import NotFoundException
from src.core.security import hash_password
from src.database.session import SessionLocal
from src.modules.roles.repository import RoleRepository
from src.modules.roles.service import RoleService

from .entity import User
from .repository import UserRepository


async def create_admin(email: str, password: str, name: str) -> str:
    async with SessionLocal() as session:
        role = await RoleService(
            RoleRepository(session)
        ).get_or_create_admin()
        assert role.id is not None

        repository = UserRepository(session)

        try:
            user = await repository.find_by_email(email)
        except NotFoundException:
            await repository.create(
                User(
                    id=None,
                    name=name,
                    email=email,
                    hashed_password=hash_password(password),
                    role_id=role.id,
                    role_name=role.name,
                )
            )
            action = "created"
        else:
            user.name = name
            user.hashed_password = hash_password(password)
            user.role_id = role.id
            user.role_name = role.name
            await repository.update(user)
            action = "updated"

        await session.commit()

    return action


def main() -> None:
    email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("ADMIN_PASSWORD", "")
    name = os.environ.get("ADMIN_NAME", "Admin").strip() or "Admin"

    if not email or not password:
        print("ADMIN_EMAIL and ADMIN_PASSWORD are required", file=sys.stderr)
        raise SystemExit(1)

    action = asyncio.run(create_admin(email, password, name))
    print(f"Admin {action}: {email}")


if __name__ == "__main__":
    main()

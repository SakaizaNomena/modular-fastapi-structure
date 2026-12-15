import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

BASE_DIR = Path(__file__).resolve().parents[2]

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def run_migrations() -> None:
    config = Config(str(BASE_DIR / "alembic.ini"))
    command.upgrade(config, "head")

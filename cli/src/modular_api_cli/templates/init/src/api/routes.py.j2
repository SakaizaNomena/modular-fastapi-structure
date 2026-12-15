from importlib import import_module
from pathlib import Path

from fastapi import APIRouter

_MODULES_DIR = Path(__file__).resolve().parents[1] / "modules"

api_router = APIRouter()

for router_file in sorted(_MODULES_DIR.glob("*/router.py")):
    module = import_module(f"src.modules.{router_file.parent.name}.router")
    api_router.include_router(module.router)

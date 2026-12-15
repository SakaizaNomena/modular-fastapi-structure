from importlib import import_module
from pathlib import Path

_MODULES_DIR = Path(__file__).resolve().parents[1] / "modules"


def _import_models() -> None:
    for model_file in sorted(_MODULES_DIR.glob("*/model.py")):
        import_module(f"src.modules.{model_file.parent.name}.model")


_import_models()

from __future__ import annotations

import os
import secrets
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import typer
from jinja2 import Environment, FileSystemLoader, StrictUndefined

PACKAGE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = PACKAGE_DIR / "templates"

_environment = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    keep_trailing_newline=True,
    undefined=StrictUndefined,
    autoescape=False,
)

GITIGNORE_PATTERNS = [
    "__pycache__/",
    "*.py[oc]",
    ".venv",
    ".env",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    ".pytest_cache/",
]


class CliError(Exception):
    pass


def render(template: str, **context: Any) -> str:
    return _environment.get_template(template).render(**context)


def find_project_root(start: Path) -> Path:
    current = start.expanduser().resolve()

    for candidate in (current, *current.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate

    raise CliError(f"No pyproject.toml found from {start}")


INIT_MARKERS = [
    "src/api/routes.py",
    "src/core/config.py",
    "src/database/base.py",
    "src/database/models.py",
    "src/database/session.py",
]

DATABASE_MARKERS = [
    "alembic.ini",
    "alembic/env.py",
    "src/database/connection.py",
]


def ensure_project_initialized(root: Path) -> None:
    missing = [item for item in INIT_MARKERS if not (root / item).is_file()]

    if missing:
        raise CliError(
            "Project is not initialized; run 'modular init' first "
            f"(missing: {', '.join(missing)})"
        )


def ensure_database_configured(root: Path) -> None:
    missing = [item for item in DATABASE_MARKERS if not (root / item).is_file()]

    if missing:
        raise CliError(
            "Database is not configured; run 'modular make:db' first "
            f"(missing: {', '.join(missing)})"
        )


def venv_python(root: Path) -> str | None:
    candidates = (
        root / ".venv" / "bin" / "python",
        root / ".venv" / "Scripts" / "python.exe",
    )

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)

    return None


def project_python(root: Path) -> str:
    override = os.environ.get("MODULAR_PYTHON")

    if override:
        return override

    python = venv_python(root)

    if python is not None:
        return python

    raise CliError(
        "No project virtual environment found; run 'uv sync' first "
        "(or set MODULAR_PYTHON to a Python interpreter)"
    )


def run_in_project(
    root: Path,
    args: list[str],
    *,
    env: dict[str, str] | None = None,
) -> None:
    typer.secho(f"$ {' '.join(args)}", fg=typer.colors.BLUE)

    completed = subprocess.run(
        args,
        cwd=root,
        env={**os.environ, **env} if env is not None else None,
    )

    if completed.returncode != 0:
        raise CliError(f"Command failed: {' '.join(args)}")


@dataclass
class Writer:
    force: bool = False
    dry_run: bool = False

    def write(self, path: Path, content: str) -> bool:
        if path.exists() and not self.force:
            typer.secho(f"skip (exists): {path}", fg=typer.colors.YELLOW)
            return False

        if self.dry_run:
            typer.secho(f"[dry-run] write: {path}", fg=typer.colors.CYAN)
            return True

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        typer.secho(f"created: {path}", fg=typer.colors.GREEN)
        return True

    def touch(self, path: Path) -> bool:
        return self.write(path, "")


def render_file(
    template_rel: str,
    destination: Path,
    writer: Writer,
    **context: Any,
) -> None:
    source = TEMPLATES_DIR / template_rel

    if source.suffix == ".j2":
        writer.write(destination, render(template_rel, **context))
    else:
        writer.write(destination, source.read_text(encoding="utf-8"))


def render_tree(
    template_dir: str,
    destination: Path,
    writer: Writer,
    **context: Any,
) -> None:
    source = TEMPLATES_DIR / template_dir

    for source_file in sorted(source.rglob("*")):
        if not source_file.is_file():
            continue

        relative = source_file.relative_to(source)

        if source_file.suffix == ".j2":
            template_name = f"{template_dir}/{relative.as_posix()}"
            writer.write(
                destination / relative.with_suffix(""),
                render(template_name, **context),
            )
        else:
            writer.write(
                destination / relative,
                source_file.read_text(encoding="utf-8"),
            )


def generate_secret_key() -> str:
    return secrets.token_urlsafe(48)


def upsert_env(
    path: Path,
    values: dict[str, str],
    dry_run: bool = False,
    *,
    overwrite: bool = True,
) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    written = set()
    updated: list[str] = []

    for line in lines:
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in line:
            updated.append(line)
            continue

        key = line.split("=", 1)[0].strip()

        if key in values:
            if overwrite:
                updated.append(f"{key}={values[key]}")
            else:
                updated.append(line)
            written.add(key)
        else:
            updated.append(line)

    for key, value in values.items():
        if key not in written:
            updated.append(f"{key}={value}")

    if dry_run:
        typer.secho(f"[dry-run] update: {path}", fg=typer.colors.CYAN)
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(updated) + "\n", encoding="utf-8")
    typer.secho(f"updated: {path}", fg=typer.colors.GREEN)


def append_gitignore_patterns(
    path: Path,
    patterns: list[str],
    dry_run: bool = False,
) -> None:
    existing = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    missing = [pattern for pattern in patterns if pattern not in existing]

    if not missing:
        return

    if dry_run:
        typer.secho(f"[dry-run] update: {path}", fg=typer.colors.CYAN)
        return

    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join([*existing, *missing]).strip() + "\n"
    path.write_text(content, encoding="utf-8")
    typer.secho(f"updated: {path}", fg=typer.colors.GREEN)


def append_gitignore(path: Path, dry_run: bool = False) -> None:
    append_gitignore_patterns(path, GITIGNORE_PATTERNS, dry_run=dry_run)


def ensure_directory(path: Path, dry_run: bool = False) -> None:
    if path.is_dir():
        return

    if dry_run:
        typer.secho(f"[dry-run] mkdir: {path}", fg=typer.colors.CYAN)
        return

    path.mkdir(parents=True, exist_ok=True)
    typer.secho(f"created: {path}", fg=typer.colors.GREEN)

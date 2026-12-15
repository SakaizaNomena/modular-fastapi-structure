from __future__ import annotations

import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import typer

from modular_api_cli.support import CliError, run_in_project


@dataclass(frozen=True)
class DatabaseOption:
    key: str
    label: str
    url: str
    package: str | None = None
    extra: str | None = None


DATABASES = {
    "sqlite": DatabaseOption(
        key="sqlite",
        label="SQLite",
        url="sqlite+aiosqlite:///./database.db",
    ),
    "postgres": DatabaseOption(
        key="postgres",
        label="PostgreSQL",
        url="postgresql+asyncpg://user:password@localhost:5432/dbname",
        package="asyncpg",
        extra="postgres",
    ),
    "mysql": DatabaseOption(
        key="mysql",
        label="MySQL",
        url="mysql+aiomysql://user:password@localhost:3306/dbname",
        package="aiomysql",
        extra="mysql",
    ),
    "mariadb": DatabaseOption(
        key="mariadb",
        label="MariaDB",
        url="mariadb+aiomysql://user:password@localhost:3306/dbname",
        package="aiomysql",
        extra="mysql",
    ),
    "mssql": DatabaseOption(
        key="mssql",
        label="Microsoft SQL Server",
        url=(
            "mssql+aioodbc://user:password@localhost:1433/dbname"
            "?driver=ODBC+Driver+18+for+SQL+Server"
        ),
        package="aioodbc",
        extra="mssql",
    ),
    "oracle": DatabaseOption(
        key="oracle",
        label="Oracle",
        url=(
            "oracle+oracledb://user:password@localhost:1521/"
            "?service_name=dbname"
        ),
        package="oracledb",
        extra="oracle",
    ),
}

DB_KEYS = tuple(DATABASES)


def resolve_database(
    value: str | None,
    *,
    interactive: bool | None,
) -> tuple[DatabaseOption, bool]:
    if value:
        key = value.strip().lower()
        option = DATABASES.get(key)

        if option is None:
            raise CliError(
                f"Unknown database '{value}' "
                f"(allowed: {', '.join(DB_KEYS)})"
            )

        return option, False

    should_prompt = (
        interactive if interactive is not None else sys.stdin.isatty()
    )

    if not should_prompt:
        return DATABASES["sqlite"], False

    typer.echo(
        "Available databases: "
        + ", ".join(f"{key} ({option.label})" for key, option in DATABASES.items())
    )

    while True:
        key = typer.prompt("Database", default="sqlite").strip().lower()
        option = DATABASES.get(key)

        if option is not None:
            return option, True

        typer.secho(
            f"error: unknown database '{key}' "
            f"(allowed: {', '.join(DB_KEYS)})",
            fg=typer.colors.RED,
            err=True,
        )


def database_for_url(url: str) -> DatabaseOption | None:
    for option in DATABASES.values():
        prefix = option.url.split("://", 1)[0] + "://"

        if url.startswith(prefix):
            return option

    return None


def database_hints(active_key: str) -> str:
    lines: list[str] = []

    for key, option in DATABASES.items():
        if key == active_key:
            continue

        lines.append(f"# {option.label}")
        lines.append(f"# DATABASE_URL={option.url}")
        lines.append("")

    return "\n".join(lines).rstrip()


def _optional_extra_exists(root: Path, extra: str) -> bool:
    path = root / "pyproject.toml"

    if not path.is_file():
        return False

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError:
        return False

    extras = data.get("project", {}).get("optional-dependencies", {})
    return extra in extras


def install_database(
    root: Path,
    option: DatabaseOption,
    *,
    install: bool,
    dry_run: bool = False,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    command = uv or "uv"
    args: list[str]

    if option.extra is None:
        args = [command, "sync"]
    elif _optional_extra_exists(root, option.extra):
        args = [command, "sync", "--extra", option.extra]
    else:
        args = [
            command,
            "add",
            "--optional",
            option.extra,
            option.package or "",
        ]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run the dependency command manually"
        )

    typer.secho(
        f"Installing {option.label} dependencies...",
        fg=typer.colors.BLUE,
    )
    run_in_project(root, args)

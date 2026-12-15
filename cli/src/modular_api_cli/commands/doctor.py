import os
import subprocess
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    DATABASE_MARKERS,
    INIT_MARKERS,
    find_project_root,
    venv_python,
)

CORE_MODULES = ["fastapi", "sqlalchemy", "alembic", "pydantic_settings"]
AUTH_MODULES = ["pwdlib", "jwt"]

DRIVER_MODULES = {
    "sqlite": "aiosqlite",
    "postgresql": "asyncpg",
    "postgres": "asyncpg",
    "mysql": "aiomysql",
    "mariadb": "aiomysql",
    "mssql": "aioodbc",
    "oracle": "oracledb",
}

AUTH_MARKERS = [
    "src/core/security.py",
    "src/modules/auth/service.py",
    "src/modules/users/model.py",
]

STATUS_COLORS = {
    "ok": typer.colors.GREEN,
    "warn": typer.colors.YELLOW,
    "fail": typer.colors.RED,
}

STATUS_LABELS = {
    "ok": " OK ",
    "warn": "WARN",
    "fail": "FAIL",
}


def _read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}

    if not path.is_file():
        return values

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()

    return values


def _driver_modules(url: str) -> list[str]:
    scheme = url.split("://", 1)[0]
    backend = scheme.split("+", 1)[0]
    module = DRIVER_MODULES.get(backend)

    return [module] if module else []


def _missing_modules(root: Path, python: str, modules: list[str]) -> list[str]:
    code = (
        "import importlib.util, sys\n"
        "missing = [name for name in sys.argv[1:] "
        "if importlib.util.find_spec(name) is None]\n"
        "print(','.join(missing))\n"
        "raise SystemExit(1 if missing else 0)"
    )

    result = subprocess.run(
        [python, "-c", code, *modules],
        cwd=root,
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        return []

    return [
        item for item in result.stdout.strip().split(",") if item
    ] or ["unknown"]


def _run_alembic_check(root: Path, python: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [python, "-m", "alembic", "check"],
        cwd=root,
        capture_output=True,
        text=True,
    )


def _emit(status: str, label: str, detail: str | None = None) -> None:
    typer.secho(
        f"[{STATUS_LABELS[status]}]",
        fg=STATUS_COLORS[status],
        nl=False,
    )
    typer.echo(f" {label}")

    if detail:
        typer.echo(f"       {detail}")


def doctor_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
):
    failures = 0

    try:
        root = find_project_root(path)
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

    typer.secho(f"Project: {root}", bold=True)
    typer.echo("")

    missing_init = [
        item for item in INIT_MARKERS if not (root / item).is_file()
    ]

    if missing_init:
        failures += 1
        _emit(
            "fail",
            "project initialized",
            f"missing: {', '.join(missing_init)}; run 'modular init'",
        )
    else:
        _emit("ok", "project initialized")

    missing_db = [
        item for item in DATABASE_MARKERS if not (root / item).is_file()
    ]

    if missing_db:
        failures += 1
        _emit(
            "fail",
            "database configured",
            f"missing: {', '.join(missing_db)}; run 'modular make:db'",
        )
    else:
        _emit("ok", "database configured")

    env_path = root / ".env"
    env = _read_env(env_path)

    if not env_path.is_file():
        failures += 1
        _emit("fail", ".env present", "run 'modular make:db'")
    else:
        _emit("ok", ".env present")

    database_url = env.get("DATABASE_URL")

    if database_url:
        _emit("ok", "DATABASE_URL configured")
    else:
        failures += 1
        _emit("fail", "DATABASE_URL configured", "missing in .env")

    secret_key = env.get("SECRET_KEY", "")

    if (
        not secret_key
        or secret_key in {"change-me", "your_secret_key_here"}
        or len(secret_key) < 32
    ):
        _emit(
            "warn",
            "SECRET_KEY configured",
            "use a random value of at least 32 characters",
        )
    else:
        _emit("ok", "SECRET_KEY configured")

    if env.get("AUTO_MIGRATE", "").lower() != "true":
        _emit(
            "warn",
            "AUTO_MIGRATE enabled",
            "set AUTO_MIGRATE=true or run migrations manually",
        )
    else:
        _emit("ok", "AUTO_MIGRATE enabled")

    venv = venv_python(root)
    override = os.environ.get("MODULAR_PYTHON")
    python = venv or override

    if venv is not None:
        _emit("ok", "project .venv present")
    elif override:
        _emit(
            "warn",
            "project .venv present",
            "using MODULAR_PYTHON for checks; run 'uv sync' for a real venv",
        )
    else:
        failures += 1
        _emit(
            "fail",
            "project .venv present",
            "run 'uv sync' to install project dependencies",
        )

    if python is not None:
        modules = [*CORE_MODULES, *_driver_modules(database_url or "")]
        missing = _missing_modules(root, python, modules)

        if missing:
            failures += 1
            _emit(
                "fail",
                "core dependencies installed",
                f"missing: {', '.join(missing)}; run 'uv sync'",
            )
        else:
            _emit("ok", "core dependencies installed")

        auth_generated = all(
            (root / item).is_file() for item in AUTH_MARKERS
        )

        if auth_generated:
            missing_auth = _missing_modules(root, python, AUTH_MODULES)

            if missing_auth:
                failures += 1
                _emit(
                    "fail",
                    "auth dependencies installed",
                    "run 'uv add \"pwdlib[argon2]\" pyjwt'",
                )
            else:
                _emit("ok", "auth dependencies installed")

        if not missing_db and database_url:
            result = _run_alembic_check(root, python)

            if result.returncode == 0:
                _emit("ok", "migrations up to date")
            else:
                failures += 1
                output = (result.stderr or result.stdout).strip()
                detail = output.splitlines()[-1] if output else "alembic check failed"
                _emit(
                    "fail",
                    "migrations up to date",
                    f"{detail}; run 'modular make:migration <message>' "
                    "then 'modular migrate'",
                )

    typer.echo("")

    if failures:
        typer.secho(
            f"{failures} check(s) failed.",
            fg=typer.colors.RED,
            bold=True,
        )
        raise typer.Exit(code=1)

    typer.secho("All checks passed.", fg=typer.colors.GREEN, bold=True)

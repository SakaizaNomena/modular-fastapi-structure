import re
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    ensure_database_configured,
    ensure_project_initialized,
    find_project_root,
    project_python,
    run_in_project,
)

AUTH_MARKERS = [
    "src/core/security.py",
    "src/modules/auth/service.py",
    "src/modules/roles/model.py",
    "src/modules/users/model.py",
    "src/modules/users/repository.py",
]

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _ensure_auth_generated(root: Path) -> None:
    missing = [item for item in AUTH_MARKERS if not (root / item).is_file()]

    if missing:
        raise CliError(
            "Auth is not generated; run 'modular make:auth' first "
            f"(missing: {', '.join(missing)})"
        )


def _resolve_email(value: str | None) -> str:
    while True:
        raw = value if value is not None else typer.prompt("Admin email")
        email = raw.strip().lower()

        if EMAIL_PATTERN.fullmatch(email):
            return email

        if value is not None:
            raise CliError(f"Invalid email address '{value}'")

        typer.secho(
            "error: invalid email address",
            fg=typer.colors.RED,
            err=True,
        )


def _resolve_password(value: str | None) -> str:
    password = (
        value
        if value is not None
        else typer.prompt("Admin password", hide_input=True)
    )

    if len(password) < 8:
        raise CliError("Password must be at least 8 characters")

    return password


def make_admin_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    email: str | None = typer.Option(
        None,
        "--email",
        "-e",
        help="Admin email (prompted when omitted).",
    ),
    password: str | None = typer.Option(
        None,
        "--password",
        help=(
            "Admin password (prompted when omitted; the interactive prompt "
            "keeps it out of shell history)."
        ),
    ),
    name: str = typer.Option(
        "Admin",
        "--name",
        help="Admin display name.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show the admin that would be created without running it.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        ensure_database_configured(root)
        _ensure_auth_generated(root)

        admin_email = _resolve_email(email)
        admin_password = _resolve_password(password)
        admin_name = name.strip() or "Admin"

        if len(admin_name) > 100:
            raise CliError("Admin name must be 100 characters or fewer")

        if dry_run:
            typer.secho(
                f"[dry-run] create admin '{admin_email}' "
                f"with role 'admin' (name: {admin_name})",
                fg=typer.colors.CYAN,
            )
            return

        run_in_project(
            root,
            [
                project_python(root),
                "-m",
                "src.modules.users.create_admin",
            ],
            env={
                "ADMIN_EMAIL": admin_email,
                "ADMIN_PASSWORD": admin_password,
                "ADMIN_NAME": admin_name,
            },
        )

        typer.secho(
            f"Admin '{admin_email}' is ready.",
            fg=typer.colors.GREEN,
            bold=True,
        )
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

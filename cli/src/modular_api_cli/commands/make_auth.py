import shutil
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_database_configured,
    ensure_directory,
    ensure_project_initialized,
    find_project_root,
    project_python,
    render_tree,
    run_in_project,
)

AUTH_TARGETS = [
    "src/core/security.py",
    "src/modules/auth",
    "src/modules/roles",
    "src/modules/users",
]

AUTH_PACKAGES = ["pwdlib[argon2]", "pyjwt"]


def _install_auth_dependencies(
    root: Path,
    *,
    install: bool,
    dry_run: bool,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    args = [uv or "uv", "add", *AUTH_PACKAGES]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run "
            "'uv add \"pwdlib[argon2]\" pyjwt' manually"
        )

    typer.secho("Installing auth dependencies...", fg=typer.colors.BLUE)
    run_in_project(root, args)


def make_auth_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing auth files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    migrate: bool = typer.Option(
        True,
        "--migrate/--no-migrate",
        help="Autogenerate and apply the Alembic migration.",
    ),
    install: bool = typer.Option(
        True,
        "--install/--no-install",
        help="Install auth dependencies (pwdlib and pyjwt) with uv.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        ensure_database_configured(root)
        existing = [root / target for target in AUTH_TARGETS if (root / target).exists()]

        if existing and not force:
            raise CliError(
                "Auth is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("auth", root, writer)
        ensure_directory(root / "alembic" / "versions", dry_run=dry_run)
        _install_auth_dependencies(
            root,
            install=install,
            dry_run=dry_run,
        )

        if migrate and not dry_run:
            python = project_python(root)
            run_in_project(
                root,
                [
                    python,
                    "-m",
                    "alembic",
                    "revision",
                    "--autogenerate",
                    "-m",
                    "add auth module",
                ],
            )
            run_in_project(
                root,
                [python, "-m", "alembic", "upgrade", "head"],
            )
            run_in_project(
                root,
                [python, "-m", "src.modules.roles.seed"],
            )

        typer.secho("Auth generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Default role 'user' is created automatically.")
        typer.echo("")
        typer.echo("Endpoints:")
        typer.echo("  POST /api/v1/auth/register")
        typer.echo("  POST /api/v1/auth/login")
        typer.echo("  GET  /api/v1/auth/me")
        typer.echo("  GET  /api/v1/users/me")
        typer.echo("  GET  /api/v1/roles/       (admin)")
        typer.echo("  POST /api/v1/roles/       (admin)")
        typer.echo("")
        typer.echo("Create an admin:")
        typer.echo("  modular make:admin")

        if not install:
            typer.echo("")
            typer.echo("Install dependencies:")
            typer.echo('  uv add "pwdlib[argon2]" pyjwt')

        if not migrate and not dry_run:
            python = project_python(root)
            typer.echo("")
            typer.echo("Apply the migration and seed the default role:")
            typer.echo(
                f'  {python} -m alembic revision --autogenerate -m "add auth module"'
            )
            typer.echo(f"  {python} -m alembic upgrade head")
            typer.echo(f"  {python} -m src.modules.roles.seed")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

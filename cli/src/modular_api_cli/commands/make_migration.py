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


def make_migration_command(
    message: str = typer.Argument(
        ...,
        help="Migration message (for example: 'add post module').",
    ),
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    autogenerate: bool = typer.Option(
        True,
        "--autogenerate/--no-autogenerate",
        help="Autogenerate the migration from the SQLAlchemy models.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show the Alembic command without running it.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        ensure_database_configured(root)

        migration_message = message.strip()

        if not migration_message:
            raise CliError("Migration message cannot be empty")

        args = [
            project_python(root),
            "-m",
            "alembic",
            "revision",
        ]

        if autogenerate:
            args.append("--autogenerate")

        args.extend(["-m", migration_message])

        if dry_run:
            typer.secho(
                f"[dry-run] $ {' '.join(args)}",
                fg=typer.colors.CYAN,
            )
            return

        run_in_project(root, args)
        typer.secho("Migration created.", fg=typer.colors.GREEN, bold=True)
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

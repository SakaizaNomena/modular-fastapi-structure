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


def migrate_command(
    revision: str = typer.Argument(
        "head",
        help="Target revision (defaults to head).",
    ),
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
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

        target = revision.strip()

        if not target:
            raise CliError("Revision cannot be empty")

        args = [
            project_python(root),
            "-m",
            "alembic",
            "upgrade",
            target,
        ]

        if dry_run:
            typer.secho(
                f"[dry-run] $ {' '.join(args)}",
                fg=typer.colors.CYAN,
            )
            return

        run_in_project(root, args)
        typer.secho(
            f"Database migrated to {target}.",
            fg=typer.colors.GREEN,
            bold=True,
        )
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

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


def rollback_command(
    steps: int = typer.Argument(
        1,
        help="Number of migrations to roll back (defaults to 1).",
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

        if steps < 1:
            raise CliError("Rollback steps must be a positive integer")

        args = [
            project_python(root),
            "-m",
            "alembic",
            "downgrade",
            f"-{steps}",
        ]

        if dry_run:
            typer.secho(
                f"[dry-run] $ {' '.join(args)}",
                fg=typer.colors.CYAN,
            )
            return

        run_in_project(root, args)
        typer.secho(
            f"Rolled back {steps} migration(s).",
            fg=typer.colors.GREEN,
            bold=True,
        )
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

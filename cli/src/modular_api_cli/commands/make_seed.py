from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_database_configured,
    ensure_project_initialized,
    find_project_root,
    render_tree,
)

SEED_TARGETS = [
    "src/database/seed.py",
    "tests/test_seed.py",
]


def make_seed_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing seed files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        ensure_database_configured(root)
        existing = [
            root / target
            for target in SEED_TARGETS
            if (root / target).exists()
        ]

        if existing and not force:
            raise CliError(
                "Seed script is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("seed", root, writer)

        typer.secho("Seed script generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Run the seed:")
        typer.echo("  uv run python -m src.database.seed")
        typer.echo("")
        typer.echo("The script inserts demo rows into empty tables and is")
        typer.echo("idempotent: existing tables are skipped.")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

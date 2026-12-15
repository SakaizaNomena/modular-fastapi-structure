import shutil
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_project_initialized,
    find_project_root,
    render_tree,
    run_in_project,
    upsert_env,
)

CACHE_TARGETS = [
    "src/core/cache.py",
    "tests/test_cache.py",
]

CACHE_ENV = {
    "REDIS_URL": "redis://localhost:6379/0",
    "CACHE_PREFIX": "app",
    "CACHE_DEFAULT_TTL": "300",
    "CACHE_ENABLED": "true",
}

CACHE_ENV_EXAMPLE = {
    **CACHE_ENV,
    "REDIS_URL": "redis://:change-me@localhost:6379/0",
}


def _install_cache_dependency(
    root: Path,
    *,
    install: bool,
    dry_run: bool,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    args = [uv or "uv", "add", "redis"]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run 'uv add redis' manually"
        )

    typer.secho("Installing cache dependency...", fg=typer.colors.BLUE)
    run_in_project(root, args)


def make_cache_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing cache files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    install: bool = typer.Option(
        True,
        "--install/--no-install",
        help="Install redis with uv.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        existing = [
            root / target
            for target in CACHE_TARGETS
            if (root / target).exists()
        ]

        if existing and not force:
            raise CliError(
                "Cache service is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("cache", root, writer)
        upsert_env(
            root / ".env",
            CACHE_ENV,
            dry_run=dry_run,
            overwrite=False,
        )
        upsert_env(
            root / ".env.example",
            CACHE_ENV_EXAMPLE,
            dry_run=dry_run,
            overwrite=False,
        )
        _install_cache_dependency(
            root,
            install=install,
            dry_run=dry_run,
        )

        typer.secho("Cache service generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Configuration written to .env:")
        typer.echo("  REDIS_URL=redis://localhost:6379/0")
        typer.echo("  CACHE_PREFIX=app")
        typer.echo("  CACHE_DEFAULT_TTL=300")
        typer.echo("  CACHE_ENABLED=true")
        typer.echo("")
        typer.echo("Usage:")
        typer.echo("  from src.core.cache import CacheService")
        typer.echo("")
        typer.echo('  await CacheService().set_json("user:1", {"name": "Alice"})')
        typer.echo('  user = await CacheService().get_json("user:1")')

        if not install:
            typer.echo("")
            typer.echo("Install dependency:")
            typer.echo("  uv add redis")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

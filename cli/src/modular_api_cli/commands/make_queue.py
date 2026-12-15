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

QUEUE_TARGETS = [
    "src/core/queue.py",
    "src/worker.py",
    "tests/test_queue.py",
]

QUEUE_ENV = {
    "REDIS_URL": "redis://localhost:6379/0",
    "QUEUE_NAME": "default",
    "QUEUE_ENABLED": "true",
}


def _install_queue_dependency(
    root: Path,
    *,
    install: bool,
    dry_run: bool,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    args = [uv or "uv", "add", "arq"]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run 'uv add arq' manually"
        )

    typer.secho("Installing queue dependency...", fg=typer.colors.BLUE)
    run_in_project(root, args)


def make_queue_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing queue files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    install: bool = typer.Option(
        True,
        "--install/--no-install",
        help="Install arq with uv.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        existing = [
            root / target
            for target in QUEUE_TARGETS
            if (root / target).exists()
        ]

        if existing and not force:
            raise CliError(
                "Queue service is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("queue", root, writer)
        upsert_env(
            root / ".env",
            QUEUE_ENV,
            dry_run=dry_run,
            overwrite=False,
        )
        upsert_env(
            root / ".env.example",
            QUEUE_ENV,
            dry_run=dry_run,
            overwrite=False,
        )
        _install_queue_dependency(
            root,
            install=install,
            dry_run=dry_run,
        )

        typer.secho("Queue service generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Configuration written to .env:")
        typer.echo("  REDIS_URL=redis://localhost:6379/0")
        typer.echo("  QUEUE_NAME=default")
        typer.echo("  QUEUE_ENABLED=true")
        typer.echo("")
        typer.echo("Enqueue a job:")
        typer.echo("  from src.core.queue import QueueService")
        typer.echo("")
        typer.echo('  job_id = await QueueService().enqueue("example_task", "hello")')
        typer.echo("")
        typer.echo("Run the worker:")
        typer.echo("  uv run arq src.worker.WorkerSettings")

        if not install:
            typer.echo("")
            typer.echo("Install dependency:")
            typer.echo("  uv add arq")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

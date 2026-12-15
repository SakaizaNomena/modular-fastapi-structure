import shutil
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    Writer,
    append_gitignore_patterns,
    ensure_project_initialized,
    find_project_root,
    render_tree,
    run_in_project,
    upsert_env,
)

UPLOAD_TARGETS = [
    "src/core/storage.py",
    "tests/test_storage.py",
]

BACKENDS = {"local", "s3"}

UPLOAD_ENV = {
    "UPLOAD_BACKEND": "local",
    "UPLOAD_DIR": "./uploads",
    "UPLOAD_BASE_URL": "/uploads",
    "UPLOAD_MAX_SIZE_MB": "10",
    "UPLOAD_ALLOWED_EXTENSIONS": ".png,.jpg,.jpeg,.gif,.webp,.pdf",
}

S3_UPLOAD_ENV = {
    "S3_BUCKET": "",
    "S3_REGION": "us-east-1",
    "S3_ENDPOINT_URL": "",
    "S3_ACCESS_KEY_ID": "",
    "S3_SECRET_ACCESS_KEY": "",
    "S3_PUBLIC_URL": "",
}


def _upload_env(backend: str, *, example: bool = False) -> dict[str, str]:
    values = {**UPLOAD_ENV, "UPLOAD_BACKEND": backend}

    if backend == "s3":
        values.update(S3_UPLOAD_ENV)
        if example:
            values["S3_ACCESS_KEY_ID"] = "change-me"
            values["S3_SECRET_ACCESS_KEY"] = "change-me"

    return values


def _install_upload_dependency(
    root: Path,
    *,
    backend: str,
    install: bool,
    dry_run: bool,
) -> None:
    if backend != "s3" or not install:
        return

    uv = shutil.which("uv")
    args = [uv or "uv", "add", "boto3"]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run 'uv add boto3' manually"
        )

    typer.secho("Installing S3 dependency...", fg=typer.colors.BLUE)
    run_in_project(root, args)


def make_upload_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    backend: str = typer.Option(
        "local",
        "--backend",
        help="Storage backend: local or s3.",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing storage files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    install: bool = typer.Option(
        True,
        "--install/--no-install",
        help="Install boto3 when the s3 backend is selected.",
    ),
):
    try:
        selected_backend = backend.strip().lower()
        if selected_backend not in BACKENDS:
            raise CliError("Backend must be either 'local' or 's3'")

        root = find_project_root(path)
        ensure_project_initialized(root)
        existing = [
            root / target
            for target in UPLOAD_TARGETS
            if (root / target).exists()
        ]

        if existing and not force:
            raise CliError(
                "Upload service is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("upload", root, writer)
        upsert_env(
            root / ".env",
            _upload_env(selected_backend),
            dry_run=dry_run,
            overwrite=False,
        )
        upsert_env(
            root / ".env.example",
            _upload_env(selected_backend, example=True),
            dry_run=dry_run,
            overwrite=False,
        )

        if selected_backend == "local":
            append_gitignore_patterns(
                root / ".gitignore",
                ["uploads/"],
                dry_run=dry_run,
            )

        _install_upload_dependency(
            root,
            backend=selected_backend,
            install=install,
            dry_run=dry_run,
        )

        typer.secho("Upload service generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Configuration written to .env:")
        typer.echo(f"  UPLOAD_BACKEND={selected_backend}")
        typer.echo("  UPLOAD_DIR=./uploads")
        typer.echo("  UPLOAD_MAX_SIZE_MB=10")
        typer.echo("")
        typer.echo("Usage:")
        typer.echo("  from src.core.storage import StorageService")
        typer.echo("")
        typer.echo('  stored = await StorageService().save(')
        typer.echo('      b"...", "photo.png", content_type="image/png"')
        typer.echo("  )")
        typer.echo("  print(stored.url)")

        if selected_backend == "local":
            typer.echo("")
            typer.echo("Serve uploads with FastAPI:")
            typer.echo("  from fastapi.staticfiles import StaticFiles")
            typer.echo('  app.mount("/uploads", StaticFiles(directory="uploads"))')

        if selected_backend == "s3" and not install:
            typer.echo("")
            typer.echo("Install dependency:")
            typer.echo("  uv add boto3")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

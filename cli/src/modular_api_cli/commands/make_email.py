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

EMAIL_TARGETS = [
    "src/core/email.py",
    "tests/test_email.py",
]

EMAIL_ENV = {
    "SMTP_HOST": "localhost",
    "SMTP_PORT": "587",
    "SMTP_USERNAME": "",
    "SMTP_PASSWORD": "",
    "SMTP_FROM": "noreply@example.com",
    "SMTP_STARTTLS": "true",
    "SMTP_USE_SSL": "false",
    "SMTP_TIMEOUT": "10",
}

EMAIL_ENV_EXAMPLE = {
    **EMAIL_ENV,
    "SMTP_PASSWORD": "change-me",
}


def _install_email_dependency(
    root: Path,
    *,
    install: bool,
    dry_run: bool,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    args = [uv or "uv", "add", "aiosmtplib"]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run "
            "'uv add aiosmtplib' manually"
        )

    typer.secho("Installing email dependency...", fg=typer.colors.BLUE)
    run_in_project(root, args)


def make_email_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing email files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    install: bool = typer.Option(
        True,
        "--install/--no-install",
        help="Install aiosmtplib with uv.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        existing = [root / target for target in EMAIL_TARGETS if (root / target).exists()]

        if existing and not force:
            raise CliError(
                "Email service is already generated, use --force to overwrite"
            )

        writer = Writer(force=force, dry_run=dry_run)
        render_tree("email", root, writer)
        upsert_env(
            root / ".env",
            EMAIL_ENV,
            dry_run=dry_run,
            overwrite=False,
        )
        upsert_env(
            root / ".env.example",
            EMAIL_ENV_EXAMPLE,
            dry_run=dry_run,
            overwrite=False,
        )
        _install_email_dependency(
            root,
            install=install,
            dry_run=dry_run,
        )

        typer.secho("Email service generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Configuration written to .env:")
        typer.echo("  SMTP_HOST=localhost")
        typer.echo("  SMTP_PORT=587")
        typer.echo("  SMTP_FROM=noreply@example.com")
        typer.echo("")
        typer.echo("Usage:")
        typer.echo("  from src.core.email import EmailService")
        typer.echo("")
        typer.echo("  await EmailService().send_email(")
        typer.echo('      to="user@example.com",')
        typer.echo('      subject="Hello",')
        typer.echo('      body="Message",')
        typer.echo("  )")

        if not install:
            typer.echo("")
            typer.echo("Install dependency:")
            typer.echo("  uv add aiosmtplib")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

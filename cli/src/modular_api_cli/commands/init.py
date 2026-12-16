from pathlib import Path

import typer

from modular_api_cli.database import (
    database_hints,
    install_database,
    resolve_database,
)
from modular_api_cli.naming import slugify
from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_directory,
    generate_secret_key,
    render_tree,
)

EMPTY_FILES = [
    "src/__init__.py",
    "src/api/__init__.py",
    "src/core/__init__.py",
    "src/database/__init__.py",
    "src/modules/__init__.py",
]


def init_command(
    path: Path = typer.Argument(
        Path("."),
        help="Directory where the project will be generated.",
    ),
    name: str | None = typer.Option(
        None,
        "--name",
        "-n",
        help="Project display name (defaults to the directory name).",
    ),
    db: str | None = typer.Option(
        None,
        "--db",
        help="Database: sqlite, postgres, mysql, mariadb, mssql or oracle.",
    ),
    interactive: bool | None = typer.Option(
        None,
        "--interactive/--no-interaction",
        help=(
            "Force or disable the database selection prompt. "
            "It is enabled automatically in a terminal when --db is omitted."
        ),
    ),
    install: bool | None = typer.Option(
        None,
        "--install/--no-install",
        help=(
            "Install the selected database driver with uv. "
            "Enabled automatically when the database is selected."
        ),
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Generate into a non-empty directory.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
):
    try:
        target = path.expanduser().resolve()

        if target.exists() and not target.is_dir():
            raise CliError(f"{target} is not a directory")

        if target.exists() and any(target.iterdir()) and not force:
            raise CliError(
                f"{target} is not empty, use --force to generate anyway"
            )

        project_name = name or target.name
        package_name = slugify(project_name)
        database, prompted = resolve_database(db, interactive=interactive)
        should_install = (
            install
            if install is not None
            else bool(db or prompted)
        )
        writer = Writer(force=force, dry_run=dry_run)

        render_tree(
            "init",
            target,
            writer,
            project_name=project_name,
            project_name_literal=repr(project_name),
            project_description=project_name.replace('"', "'"),
            project_slug=package_name,
            database_label=database.label,
            database_url=database.url,
            database_hints=database_hints(database.key),
            secret_key=generate_secret_key(),
        )

        for relative in EMPTY_FILES:
            writer.touch(target / relative)

        ensure_directory(target / "alembic" / "versions", dry_run=dry_run)
        install_database(
            target,
            database,
            install=should_install,
            dry_run=dry_run,
        )

        typer.secho(
            f"Project '{project_name}' generated in {target}",
            fg=typer.colors.GREEN,
            bold=True,
        )
        typer.echo("")
        typer.echo("Next steps:")

        if target != Path.cwd().resolve():
            typer.echo(f"  cd {target}")

        if not should_install or dry_run:
            if database.extra:
                typer.echo(f"  uv sync --extra {database.extra}")
            else:
                typer.echo("  uv sync")

        typer.echo("  modular make:module post --field title:str --field body:text?")
        typer.echo("  modular make:auth")
        typer.echo("  modular make:admin")
        typer.echo("  uv run fastapi dev main.py")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

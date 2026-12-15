import tomllib
from pathlib import Path

import typer

from modular_api_cli.database import (
    database_for_url,
    database_hints,
    install_database,
    resolve_database,
)
from modular_api_cli.naming import slugify
from modular_api_cli.support import (
    CliError,
    Writer,
    append_gitignore,
    ensure_directory,
    find_project_root,
    generate_secret_key,
    project_python,
    render_file,
    run_in_project,
    upsert_env,
)

DB_FILES = [
    "src/database/base.py",
    "src/database/connection.py",
    "src/database/session.py",
    "src/database/models.py",
    "src/database/migrations.py",
    "src/core/config.py.j2",
    "alembic.ini",
    "alembic/env.py",
    "alembic/script.py.mako",
]


def _project_name(root: Path) -> str:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    return data.get("project", {}).get("name") or root.name


def make_db_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    url: str | None = typer.Option(
        None,
        "--url",
        help="Custom SQLAlchemy database URL (overrides --db).",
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
        help="Overwrite existing database files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show changes without writing them.",
    ),
    migrate: bool = typer.Option(
        True,
        "--migrate/--no-migrate",
        help="Run 'alembic upgrade head' after writing the configuration.",
    ),
):
    try:
        root = find_project_root(path)

        if url and db:
            raise CliError("--url and --db cannot be combined")

        if url:
            database = database_for_url(url)
            database_url = url
            database_label = database.label if database else "Custom"
            hints = database_hints(database.key if database else "custom")
            prompted = False
        else:
            database, prompted = resolve_database(
                db, interactive=interactive
            )
            database_url = database.url
            database_label = database.label
            hints = database_hints(database.key)

        should_install = (
            install
            if install is not None
            else bool(db or prompted)
            or (url is not None and database is not None)
        )

        if should_install and database is None:
            raise CliError(
                "Cannot infer the database driver from --url; use --db instead"
            )

        project_name = _project_name(root)
        writer = Writer(force=force, dry_run=dry_run)
        context = {
            "project_name_literal": repr(project_name),
            "project_description": project_name.replace('"', "'"),
            "project_slug": slugify(project_name),
            "secret_key": generate_secret_key(),
        }

        for relative in DB_FILES:
            destination = relative.removesuffix(".j2")
            render_file(f"init/{relative}", root / destination, writer, **context)

        ensure_directory(root / "alembic" / "versions", dry_run=dry_run)
        append_gitignore(root / ".gitignore", dry_run=dry_run)

        env_path = root / ".env"

        if env_path.exists():
            upsert_env(
                env_path,
                {
                    "DATABASE_URL": database_url,
                    "AUTO_MIGRATE": "true",
                },
                dry_run=dry_run,
            )
        else:
            render_file(
                "init/.env.j2",
                env_path,
                writer,
                database_label=database_label,
                database_url=database_url,
                database_hints=hints,
                secret_key=generate_secret_key(),
            )

        if should_install:
            install_database(root, database, install=True, dry_run=dry_run)
        elif database is not None and database.extra:
            typer.secho(
                f"warning: driver not installed; run "
                f"'uv sync --extra {database.extra}'",
                fg=typer.colors.YELLOW,
                err=True,
            )
        elif database is None:
            typer.secho(
                "warning: custom database URL; install its driver manually",
                fg=typer.colors.YELLOW,
                err=True,
            )

        main_path = root / "main.py"

        if not main_path.exists():
            render_file("init/main.py.j2", main_path, writer, **context)
        elif "run_migrations" not in main_path.read_text(encoding="utf-8"):
            typer.secho(
                "warning: main.py does not call run_migrations(); "
                "wire it in the lifespan to use AUTO_MIGRATE",
                fg=typer.colors.YELLOW,
                err=True,
            )

        if migrate and not dry_run:
            run_in_project(
                root,
                [project_python(root), "-m", "alembic", "upgrade", "head"],
            )

        typer.secho("Database configuration ready.", fg=typer.colors.GREEN)
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

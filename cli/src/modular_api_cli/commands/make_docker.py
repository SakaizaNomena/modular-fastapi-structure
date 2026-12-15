from pathlib import Path

import typer

from modular_api_cli.database import DATABASES, database_for_url
from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_project_initialized,
    find_project_root,
    render_tree,
)

DOCKER_TARGETS = [
    "Dockerfile",
    ".dockerignore",
    "docker-compose.yml",
]


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}

    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")

    return values


def _python_version(root: Path) -> str:
    path = root / ".python-version"

    if path.is_file():
        value = path.read_text(encoding="utf-8").strip().splitlines()[0]
        parts = value.split(".")
        if len(parts) >= 2:
            return ".".join(parts[:2])

    return "3.12"


def _upload_mount(root: Path, env: dict[str, str]) -> str | None:
    if not (root / "src" / "core" / "storage.py").is_file():
        return None

    if env.get("UPLOAD_BACKEND", "local").strip().lower() == "s3":
        return None

    upload_dir = env.get("UPLOAD_DIR", "./uploads").strip()
    if not upload_dir:
        upload_dir = "./uploads"

    if upload_dir.startswith("/"):
        return upload_dir

    relative = upload_dir.removeprefix("./").strip("/")
    if not relative or ".." in Path(relative).parts:
        relative = "uploads"

    return f"/app/{relative}"


def make_docker_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    db: str | None = typer.Option(
        None,
        "--db",
        help=(
            "Database service: sqlite, postgres, mysql, mariadb, mssql "
            "or oracle (defaults to DATABASE_URL in .env)."
        ),
    ),
    redis: bool | None = typer.Option(
        None,
        "--redis/--no-redis",
        help=(
            "Include a Redis service. Auto-enabled when "
            "src/core/cache.py or src/core/queue.py exists."
        ),
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing Docker files.",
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
        existing = [
            root / target
            for target in DOCKER_TARGETS
            if (root / target).exists()
        ]

        if existing and not force:
            raise CliError(
                "Docker files are already generated, use --force to overwrite"
            )

        env = _read_env(root / ".env")

        if db:
            option = DATABASES.get(db.strip().lower())
            if option is None:
                allowed = ", ".join(DATABASES)
                raise CliError(
                    f"Unknown database '{db}' (allowed: {allowed})"
                )
            database = option.key
        else:
            url = env.get("DATABASE_URL")
            option = database_for_url(url) if url else DATABASES["sqlite"]
            database = option.key if option is not None else "external"

        extra_arg = f" --extra {option.extra}" if option and option.extra else ""
        with_redis = (
            redis
            if redis is not None
            else (
                (root / "src" / "core" / "cache.py").is_file()
                or (root / "src" / "core" / "queue.py").is_file()
            )
        )
        upload_mount = _upload_mount(root, env)

        writer = Writer(force=force, dry_run=dry_run)
        render_tree(
            "docker",
            root,
            writer,
            database=database,
            extra_arg=extra_arg,
            python_version=_python_version(root),
            with_redis=with_redis,
            with_uploads=upload_mount is not None,
            upload_mount=upload_mount or "/app/uploads",
        )

        typer.secho("Docker files generated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo(f"Database: {database}")
        typer.echo(f"Redis service: {'included' if with_redis else 'not included'}")
        if upload_mount is not None:
            typer.echo(f"Upload volume: {upload_mount}")
        typer.echo("")
        typer.echo("Next steps:")
        typer.echo("  docker compose up --build")
        typer.echo("  docker compose down")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

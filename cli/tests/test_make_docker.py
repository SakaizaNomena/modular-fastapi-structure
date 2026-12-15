from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path, *extra_args):
    result = runner.invoke(
        app,
        ["init", str(tmp_path / "demo"), *extra_args],
    )
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_docker_generates_sqlite_files(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert (project / "Dockerfile").is_file()
    assert (project / ".dockerignore").is_file()
    assert (project / "docker-compose.yml").is_file()
    assert "Database: sqlite" in result.output
    assert "Redis service: not included" in result.output

    dockerfile = (project / "Dockerfile").read_text(encoding="utf-8")
    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")
    dockerignore = (project / ".dockerignore").read_text(encoding="utf-8")

    assert "uv sync --no-dev\n" in dockerfile
    assert "fastapi" in dockerfile
    assert "sqlite+aiosqlite:////data/database.db" in compose
    assert "app_data:/data" in compose
    assert "  db:\n" not in compose
    assert ".env" in dockerignore
    assert ".venv/" in dockerignore


def test_make_docker_generates_postgres_service_and_extra(tmp_path):
    project = _init_project(tmp_path, "--db", "postgres", "--no-install")

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert "Database: postgres" in result.output

    dockerfile = (project / "Dockerfile").read_text(encoding="utf-8")
    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")

    assert "uv sync --no-dev --extra postgres" in dockerfile
    assert "postgres:17-alpine" in compose
    assert "postgresql+asyncpg://" in compose
    assert "pg_data:/var/lib/postgresql/data" in compose
    assert "condition: service_healthy" in compose


def test_make_docker_generates_mysql_and_mariadb_services(tmp_path):
    for database, image in (
        ("mysql", "mysql:8.4"),
        ("mariadb", "mariadb:11"),
    ):
        project = _init_project(
            tmp_path / database,
            "--db",
            database,
            "--no-install",
        )
        result = runner.invoke(
            app,
            ["make:docker", "--path", str(project)],
        )

        assert result.exit_code == 0, result.output
        compose = (project / "docker-compose.yml").read_text(encoding="utf-8")
        dockerfile = (project / "Dockerfile").read_text(encoding="utf-8")

        assert image in compose
        assert f"{database}+aiomysql://" in compose
        assert "uv sync --no-dev --extra mysql" in dockerfile


def test_make_docker_generates_external_database_compose(tmp_path):
    project = _init_project(tmp_path, "--db", "oracle", "--no-install")

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert "Database: oracle" in result.output

    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")
    dockerfile = (project / "Dockerfile").read_text(encoding="utf-8")

    assert "External" in compose or "external database" in compose
    assert "  db:\n" not in compose
    assert "uv sync --no-dev --extra oracle" in dockerfile


def test_make_docker_auto_includes_redis_and_uploads(tmp_path):
    project = _init_project(tmp_path)

    assert (
        runner.invoke(
            app,
            ["make:cache", "--path", str(project), "--no-install"],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            ["make:upload", "--path", str(project), "--no-install"],
        ).exit_code
        == 0
    )

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert "Redis service: included" in result.output
    assert "Upload volume: /app/uploads" in result.output

    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")

    assert "redis:7-alpine" in compose
    assert "REDIS_URL: redis://redis:6379/0" in compose
    assert "uploads:/app/uploads" in compose


def test_make_docker_auto_includes_redis_for_queue(tmp_path):
    project = _init_project(tmp_path)

    assert (
        runner.invoke(
            app,
            ["make:queue", "--path", str(project), "--no-install"],
        ).exit_code
        == 0
    )

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert "Redis service: included" in result.output
    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")
    assert "redis:7-alpine" in compose


def test_make_docker_can_disable_redis(tmp_path):
    project = _init_project(tmp_path)

    assert (
        runner.invoke(
            app,
            ["make:cache", "--path", str(project), "--no-install"],
        ).exit_code
        == 0
    )

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project), "--no-redis"],
    )

    assert result.exit_code == 0, result.output
    assert "Redis service: not included" in result.output
    compose = (project / "docker-compose.yml").read_text(encoding="utf-8")
    assert "redis:7-alpine" not in compose


def test_make_docker_refuses_existing_files(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:docker", "--path", str(project)]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Docker files are already generated" in result.output
    assert "use --force" in result.output


def test_make_docker_force_overwrites(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:docker", "--path", str(project)]

    assert runner.invoke(app, args).exit_code == 0
    (project / "Dockerfile").write_text("custom\n", encoding="utf-8")

    result = runner.invoke(app, [*args, "--force"])

    assert result.exit_code == 0, result.output
    assert "FROM python:" in (project / "Dockerfile").read_text(
        encoding="utf-8"
    )


def test_make_docker_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "Dockerfile").exists()
    assert not (project / ".dockerignore").exists()
    assert not (project / "docker-compose.yml").exists()


def test_make_docker_rejects_invalid_database(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project), "--db", "ftp"],
    )

    assert result.exit_code == 1
    assert "Unknown database 'ftp'" in result.output


def test_make_docker_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:docker", "--path", str(project)],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output

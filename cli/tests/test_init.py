from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def test_init_generates_project(tmp_path):
    target = tmp_path / "demo"

    result = runner.invoke(app, ["init", str(target)])

    assert result.exit_code == 0, result.output
    assert (target / "main.py").is_file()
    assert (target / "pyproject.toml").is_file()
    assert (target / ".env").is_file()
    assert (target / "alembic.ini").is_file()
    assert (target / "alembic" / "env.py").is_file()
    assert (target / "src" / "api" / "routes.py").is_file()
    assert (target / "src" / "database" / "models.py").is_file()
    assert (target / "tests" / "conftest.py").is_file()
    assert (target / "README.md").is_file()
    assert (target / ".pre-commit-config.yaml").is_file()

    pyproject = (target / "pyproject.toml").read_text(encoding="utf-8")
    assert 'select = ["E4", "E7", "E9", "F"]' in pyproject
    assert '"ruff>=0.14.0"' in pyproject
    assert '"pre-commit>=4.3.0"' in pyproject

    readme = (target / "README.md").read_text(encoding="utf-8")
    assert "# demo" in readme
    assert "modular make:auth" in readme

    conftest = (target / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert "import pytest  # noqa: E402" in conftest
    assert 'os.environ.get("TEST_DATABASE_URL"' in conftest

    source = (target / "src" / "api" / "routes.py").read_text(encoding="utf-8")
    assert "_MODULES_DIR" in source

    base = (target / "src" / "database" / "base.py").read_text(encoding="utf-8")
    assert "naming_convention=NAMING_CONVENTION" in base
    assert '"fk": "fk_%(table_name)s_%(column_0_name)s_%(refered_table_name)s"' not in base
    assert '"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"' in base

    env = (target / ".env").read_text(encoding="utf-8")
    assert "DATABASE_URL=sqlite+aiosqlite:///./database.db" in env
    assert "# DATABASE_URL=postgresql+asyncpg://" in env
    assert "# DATABASE_URL=mysql+aiomysql://" in env
    assert "# DATABASE_URL=mariadb+aiomysql://" in env
    assert "# DATABASE_URL=mssql+aioodbc://" in env
    assert "# DATABASE_URL=oracle+oracledb://" in env

    env_example = (target / ".env.example").read_text(encoding="utf-8")
    assert "DATABASE_URL=sqlite+aiosqlite:///./database.db" in env_example
    assert "# DATABASE_URL=postgresql+asyncpg://" in env_example
    assert "SECRET_KEY=change-me" in env_example


def test_init_selects_postgres_without_installing(tmp_path):
    target = tmp_path / "pg"

    result = runner.invoke(
        app,
        ["init", str(target), "--db", "postgres", "--no-install"],
    )

    assert result.exit_code == 0, result.output

    env = (target / ".env").read_text(encoding="utf-8")
    assert "# Active database: PostgreSQL." in env
    assert "\nDATABASE_URL=postgresql+asyncpg://" in env
    assert "# DATABASE_URL=sqlite+aiosqlite:///./database.db" in env
    assert "# DATABASE_URL=mysql+aiomysql://" in env
    assert "uv sync --extra postgres" in result.output
    assert not (target / ".venv").exists()


def test_init_interactive_database_selection(tmp_path):
    target = tmp_path / "mysql"

    result = runner.invoke(
        app,
        ["init", str(target), "--interactive", "--no-install"],
        input="mysql\n",
    )

    assert result.exit_code == 0, result.output

    env = (target / ".env").read_text(encoding="utf-8")
    assert "# Active database: MySQL." in env
    assert "\nDATABASE_URL=mysql+aiomysql://" in env
    assert "# DATABASE_URL=sqlite+aiosqlite:///./database.db" in env


def test_init_rejects_unknown_database(tmp_path):
    result = runner.invoke(
        app,
        ["init", str(tmp_path / "demo"), "--db", "postgresql", "--no-install"],
    )

    assert result.exit_code == 1
    assert "Unknown database 'postgresql'" in result.output


def test_init_refuses_non_empty_directory(tmp_path):
    (tmp_path / "existing.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, ["init", str(tmp_path)])

    assert result.exit_code == 1
    assert "not empty" in result.output


def test_init_force_overwrites(tmp_path):
    (tmp_path / "existing.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, ["init", str(tmp_path), "--force"])

    assert result.exit_code == 0, result.output
    assert (tmp_path / "main.py").is_file()


def test_init_dry_run_writes_nothing(tmp_path):
    target = tmp_path / "dry"

    result = runner.invoke(app, ["init", str(target), "--dry-run"])

    assert result.exit_code == 0, result.output
    assert not target.exists()


def test_init_in_current_directory_omits_cd_hint(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["init", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert "  cd " not in result.output


def test_init_interactive_accepts_index_and_retries(tmp_path):
    target = tmp_path / "mariadb"

    result = runner.invoke(
        app,
        ["init", str(target), "--interactive", "--no-install"],
        input="99\n3\n",
    )

    assert result.exit_code == 0, result.output
    assert "[0] SQLite (sqlite)" in result.output
    assert "[3] MariaDB (mariadb)" in result.output
    assert 'Invalid database "99"' in result.output

    env = (target / ".env").read_text(encoding="utf-8")
    assert "# Active database: MariaDB." in env
    assert "\nDATABASE_URL=mariadb+aiomysql://" in env

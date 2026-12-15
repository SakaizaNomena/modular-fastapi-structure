from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def test_make_db_adds_configuration_to_existing_project(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:db", "--path", str(tmp_path), "--no-migrate"],
    )

    assert result.exit_code == 0, result.output
    assert (tmp_path / "alembic.ini").is_file()
    assert (tmp_path / "src" / "database" / "session.py").is_file()
    assert (tmp_path / "main.py").is_file()

    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "DATABASE_URL=sqlite+aiosqlite:///./database.db" in env
    assert "AUTO_MIGRATE=true" in env
    assert "SECRET_KEY=" in env
    assert "# DATABASE_URL=postgresql+asyncpg://" in env
    assert "# DATABASE_URL=mysql+aiomysql://" in env


def test_make_db_selects_database(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "make:db",
            "--path",
            str(tmp_path),
            "--db",
            "mssql",
            "--no-install",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 0, result.output

    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "# Active database: Microsoft SQL Server." in env
    assert "\nDATABASE_URL=mssql+aioodbc://" in env
    assert "# DATABASE_URL=sqlite+aiosqlite:///./database.db" in env
    assert "uv sync --extra mssql" in result.output


def test_make_db_interactive_database_selection(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "make:db",
            "--path",
            str(tmp_path),
            "--interactive",
            "--no-install",
            "--no-migrate",
        ],
        input="mariadb\n",
    )

    assert result.exit_code == 0, result.output

    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "# Active database: MariaDB." in env
    assert "\nDATABASE_URL=mariadb+aiomysql://" in env
    assert "# DATABASE_URL=mysql+aiomysql://" in env


def test_make_db_rejects_url_and_db(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "make:db",
            "--path",
            str(tmp_path),
            "--url",
            "sqlite+aiosqlite:///./database.db",
            "--db",
            "postgres",
            "--no-install",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 1
    assert "--url and --db cannot be combined" in result.output


def test_make_db_keeps_existing_env_values(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "SECRET_KEY=keep-me\nAUTO_MIGRATE=false\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:db", "--path", str(tmp_path), "--no-migrate"],
    )

    assert result.exit_code == 0, result.output

    env = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "SECRET_KEY=keep-me" in env
    assert "AUTO_MIGRATE=true" in env
    assert "DATABASE_URL=sqlite+aiosqlite:///./database.db" in env

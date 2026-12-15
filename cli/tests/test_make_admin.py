import sqlite3

from typer.testing import CliRunner

from modular_api_cli.commands import make_admin
from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def _make_auth(project):
    result = runner.invoke(
        app,
        [
            "make:auth",
            "--path",
            str(project),
            "--no-migrate",
            "--no-install",
        ],
    )
    assert result.exit_code == 0, result.output


def test_make_admin_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "admin@example.com",
            "--password",
            "secret123",
        ],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output


def test_make_admin_requires_database_config(tmp_path):
    project = _init_project(tmp_path)
    _make_auth(project)
    (project / "alembic.ini").unlink()

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "admin@example.com",
            "--password",
            "secret123",
        ],
    )

    assert result.exit_code == 1
    assert "Database is not configured" in result.output


def test_make_admin_requires_auth(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "admin@example.com",
            "--password",
            "secret123",
        ],
    )

    assert result.exit_code == 1
    assert "Auth is not generated" in result.output
    assert "modular make:auth" in result.output


def test_make_admin_passes_credentials_via_environment(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    _make_auth(project)
    calls = []

    monkeypatch.setattr(
        make_admin,
        "run_in_project",
        lambda root, args, env=None: calls.append((args, env)),
    )

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "Admin@Example.com",
            "--password",
            "secret123",
            "--name",
            "Root",
        ],
    )

    assert result.exit_code == 0, result.output
    assert len(calls) == 1

    args, env = calls[0]
    assert args[-2:] == ["-m", "src.modules.users.create_admin"]
    assert "secret123" not in args
    assert env == {
        "ADMIN_EMAIL": "admin@example.com",
        "ADMIN_PASSWORD": "secret123",
        "ADMIN_NAME": "Root",
    }


def test_make_admin_prompts_for_email_and_password(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    _make_auth(project)
    calls = []

    monkeypatch.setattr(
        make_admin,
        "run_in_project",
        lambda root, args, env=None: calls.append((args, env)),
    )

    result = runner.invoke(
        app,
        ["make:admin", "--path", str(project)],
        input="admin@example.com\nsecret123\n",
    )

    assert result.exit_code == 0, result.output
    assert calls[0][1]["ADMIN_EMAIL"] == "admin@example.com"
    assert calls[0][1]["ADMIN_PASSWORD"] == "secret123"


def test_make_admin_rejects_short_password(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    _make_auth(project)

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "admin@example.com",
            "--password",
            "short",
        ],
    )

    assert result.exit_code == 1
    assert "at least 8 characters" in result.output


def test_make_admin_dry_run_does_not_run(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    _make_auth(project)
    calls = []

    monkeypatch.setattr(
        make_admin,
        "run_in_project",
        lambda root, args, env=None: calls.append((args, env)),
    )

    result = runner.invoke(
        app,
        [
            "make:admin",
            "--path",
            str(project),
            "--email",
            "admin@example.com",
            "--password",
            "secret123",
            "--dry-run",
        ],
    )

    assert result.exit_code == 0, result.output
    assert calls == []
    assert "[dry-run]" in result.output


def test_make_admin_creates_and_reuses_admin_user(tmp_path):
    project = _init_project(tmp_path)
    result = runner.invoke(
        app,
        ["make:auth", "--path", str(project), "--no-install"],
    )
    assert result.exit_code == 0, result.output

    args = [
        "make:admin",
        "--path",
        str(project),
        "--email",
        "admin@example.com",
        "--password",
        "secret123",
        "--name",
        "Root",
    ]

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output

    with sqlite3.connect(project / "database.db") as connection:
        users = connection.execute(
            """
            SELECT users.email, users.name, roles.name
            FROM users
            JOIN roles ON roles.id = users.role_id
            """
        ).fetchall()

    assert users == [("admin@example.com", "Root", "admin")]

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output

    with sqlite3.connect(project / "database.db") as connection:
        users = connection.execute(
            """
            SELECT users.email, users.name, roles.name
            FROM users
            JOIN roles ON roles.id = users.role_id
            """
        ).fetchall()

    assert users == [("admin@example.com", "Root", "admin")]

import pytest
from typer.testing import CliRunner

from modular_api_cli.commands import make_auth
from modular_api_cli.main import app
from modular_api_cli.support import CliError

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_auth_generates_files(tmp_path):
    project = _init_project(tmp_path)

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
    assert (project / "src" / "core" / "security.py").is_file()
    assert (project / "src" / "modules" / "roles" / "model.py").is_file()
    assert (project / "src" / "modules" / "roles" / "router.py").is_file()
    assert (project / "src" / "modules" / "roles" / "seed.py").is_file()
    assert (project / "src" / "modules" / "users" / "model.py").is_file()
    assert (project / "src" / "modules" / "auth" / "router.py").is_file()
    assert (project / "tests" / "test_auth.py").is_file()
    assert (project / "tests" / "test_roles.py").is_file()

    model = (
        project / "src" / "modules" / "users" / "model.py"
    ).read_text(encoding="utf-8")
    assert '__tablename__ = "users"' in model
    assert "email: Mapped[str] = mapped_column(String(255), unique=True, index=True)" in model
    assert 'ForeignKey("roles.id", ondelete="RESTRICT")' in model

    router = (
        project / "src" / "modules" / "auth" / "router.py"
    ).read_text(encoding="utf-8")
    assert 'prefix="/auth"' in router
    assert "require_admin" in (
        project / "src" / "modules" / "auth" / "dependencies.py"
    ).read_text(encoding="utf-8")
    assert "GET  /api/v1/auth/me" in result.output
    assert "POST /api/v1/roles/" in result.output
    assert "uv add" in result.output
    assert "Default role 'user' is created automatically." in result.output


def test_make_auth_refuses_existing(tmp_path):
    project = _init_project(tmp_path)
    args = [
        "make:auth",
        "--path",
        str(project),
        "--no-migrate",
        "--no-install",
    ]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Auth is already generated" in result.output
    assert "use --force" in result.output


def test_make_auth_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:auth", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "src" / "modules" / "auth").exists()
    assert not (project / "src" / "modules" / "users").exists()


def test_make_auth_seeds_default_role(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:auth",
            "--path",
            str(project),
            "--no-install",
        ],
    )

    assert result.exit_code == 0, result.output

    import sqlite3

    with sqlite3.connect(project / "database.db") as connection:
        roles = {
            row[0]
            for row in connection.execute("SELECT name FROM roles")
        }

    assert roles == {"user"}


def test_make_auth_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:auth", "--path", str(project), "--no-migrate", "--no-install"],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_auth_requires_database_config(tmp_path):
    project = _init_project(tmp_path)
    (project / "alembic.ini").unlink()

    result = runner.invoke(
        app,
        ["make:auth", "--path", str(project), "--no-migrate", "--no-install"],
    )

    assert result.exit_code == 1
    assert "Database is not configured" in result.output
    assert "modular make:db" in result.output


def test_make_auth_install_runs_uv_add(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(make_auth.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        make_auth,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    make_auth._install_auth_dependencies(
        tmp_path,
        install=True,
        dry_run=False,
    )

    assert calls == [
        ["/usr/bin/uv", "add", "pwdlib[argon2]", "pyjwt"]
    ]


def test_make_auth_install_can_be_skipped(tmp_path):
    calls = []

    make_auth._install_auth_dependencies(
        tmp_path,
        install=False,
        dry_run=False,
    )

    assert calls == []


def test_make_auth_install_requires_uv(tmp_path, monkeypatch):
    monkeypatch.setattr(make_auth.shutil, "which", lambda name: None)

    with pytest.raises(CliError):
        make_auth._install_auth_dependencies(
            tmp_path,
            install=True,
            dry_run=False,
        )

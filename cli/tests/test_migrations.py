from typer.testing import CliRunner

from modular_api_cli.commands import make_migration, migrate, rollback
from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_migration_runs_alembic(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        make_migration,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        [
            "make:migration",
            "add post module",
            "--path",
            str(project),
        ],
    )

    assert result.exit_code == 0, result.output
    assert calls[0][1:] == [
        "-m",
        "alembic",
        "revision",
        "--autogenerate",
        "-m",
        "add post module",
    ]


def test_make_migration_can_create_empty_revision(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        make_migration,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        [
            "make:migration",
            "add indexes",
            "--path",
            str(project),
            "--no-autogenerate",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "--autogenerate" not in calls[0]
    assert calls[0][-2:] == ["-m", "add indexes"]


def test_migrate_defaults_to_head(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        migrate,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        ["migrate", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert calls[0][1:] == ["-m", "alembic", "upgrade", "head"]


def test_migrate_accepts_revision(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        migrate,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        ["migrate", "abc123", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert calls[0][-1] == "abc123"


def test_rollback_downgrades_steps(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        rollback,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        ["rollback", "2", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert calls[0][1:] == ["-m", "alembic", "downgrade", "-2"]


def test_rollback_rejects_non_positive_steps(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["rollback", "0", "--path", str(project)],
    )

    assert result.exit_code == 1
    assert "positive integer" in result.output


def test_migration_commands_support_dry_run(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        migrate,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    result = runner.invoke(
        app,
        ["migrate", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert calls == []
    assert "[dry-run]" in result.output

from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_doctor_requires_project(tmp_path):
    result = runner.invoke(app, ["doctor", "--path", str(tmp_path)])

    assert result.exit_code == 1
    assert "No pyproject.toml found" in result.output


def test_doctor_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["doctor", "--path", str(project)])

    assert result.exit_code == 1
    assert "project initialized" in result.output
    assert "modular init" in result.output


def test_doctor_accepts_initialized_project(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(app, ["doctor", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert "All checks passed." in result.output


def test_doctor_detects_missing_env(tmp_path):
    project = _init_project(tmp_path)
    (project / ".env").unlink()

    result = runner.invoke(app, ["doctor", "--path", str(project)])

    assert result.exit_code == 1
    assert ".env present" in result.output


def test_doctor_detects_pending_migration(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--field",
            "title:str",
            "--no-migrate",
        ],
    )
    assert result.exit_code == 0, result.output

    result = runner.invoke(app, ["doctor", "--path", str(project)])

    assert result.exit_code == 1
    assert "migrations up to date" in result.output
    assert "modular make:migration" in result.output

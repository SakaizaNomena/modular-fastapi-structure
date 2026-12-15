import pytest
from typer.testing import CliRunner

from modular_api_cli.commands import make_email
from modular_api_cli.main import app
from modular_api_cli.support import CliError

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_email_generates_files_and_env(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:email", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 0, result.output
    assert (project / "src" / "core" / "email.py").is_file()
    assert (project / "tests" / "test_email.py").is_file()
    assert "SMTP_HOST=localhost" in result.output
    assert "uv add aiosmtplib" in result.output

    env = (project / ".env").read_text(encoding="utf-8")
    example = (project / ".env.example").read_text(encoding="utf-8")

    for key in (
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USERNAME",
        "SMTP_PASSWORD",
        "SMTP_FROM",
        "SMTP_STARTTLS",
        "SMTP_USE_SSL",
        "SMTP_TIMEOUT",
    ):
        assert f"{key}=" in env
        assert f"{key}=" in example

    assert "SMTP_PASSWORD=\n" in env
    assert "SMTP_PASSWORD=change-me" in example


def test_make_email_refuses_existing(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:email", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Email service is already generated" in result.output
    assert "use --force" in result.output


def test_make_email_preserves_existing_env_values(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:email", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0
    env_path = project / ".env"
    env_path.write_text(
        env_path.read_text(encoding="utf-8").replace(
            "SMTP_HOST=localhost",
            "SMTP_HOST=smtp.custom.test",
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, [*args, "--force"])

    assert result.exit_code == 0, result.output
    assert "SMTP_HOST=smtp.custom.test" in env_path.read_text(encoding="utf-8")


def test_make_email_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)
    env_before = (project / ".env").read_text(encoding="utf-8")
    example_before = (project / ".env.example").read_text(encoding="utf-8")

    result = runner.invoke(
        app,
        ["make:email", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "src" / "core" / "email.py").exists()
    assert not (project / "tests" / "test_email.py").exists()
    assert (project / ".env").read_text(encoding="utf-8") == env_before
    assert (project / ".env.example").read_text(encoding="utf-8") == example_before


def test_make_email_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:email", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_email_install_runs_uv_add(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(make_email.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        make_email,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    make_email._install_email_dependency(
        tmp_path,
        install=True,
        dry_run=False,
    )

    assert calls == [["/usr/bin/uv", "add", "aiosmtplib"]]


def test_make_email_install_can_be_skipped(tmp_path):
    calls = []

    make_email._install_email_dependency(
        tmp_path,
        install=False,
        dry_run=False,
    )

    assert calls == []


def test_make_email_install_requires_uv(tmp_path, monkeypatch):
    monkeypatch.setattr(make_email.shutil, "which", lambda name: None)

    with pytest.raises(CliError):
        make_email._install_email_dependency(
            tmp_path,
            install=True,
            dry_run=False,
        )

import pytest
from typer.testing import CliRunner

from modular_api_cli.commands import make_queue
from modular_api_cli.main import app
from modular_api_cli.support import CliError

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_queue_generates_files_and_env(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:queue", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 0, result.output
    assert (project / "src" / "core" / "queue.py").is_file()
    assert (project / "src" / "worker.py").is_file()
    assert (project / "tests" / "test_queue.py").is_file()
    assert "Queue service generated." in result.output
    assert "arq src.worker.WorkerSettings" in result.output
    assert "uv add arq" in result.output

    env = (project / ".env").read_text(encoding="utf-8")
    example = (project / ".env.example").read_text(encoding="utf-8")

    for key in ("REDIS_URL", "QUEUE_NAME", "QUEUE_ENABLED"):
        assert f"{key}=" in env
        assert f"{key}=" in example

    assert "QUEUE_NAME=default" in env
    worker = (project / "src" / "worker.py").read_text(encoding="utf-8")
    assert "class WorkerSettings" in worker
    assert "example_task" in worker


def test_make_queue_refuses_existing(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:queue", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Queue service is already generated" in result.output
    assert "use --force" in result.output


def test_make_queue_preserves_env_values(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:queue", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0
    env_path = project / ".env"
    env_path.write_text(
        env_path.read_text(encoding="utf-8").replace(
            "REDIS_URL=redis://localhost:6379/0",
            "REDIS_URL=redis://custom:6380/2",
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, [*args, "--force"])

    assert result.exit_code == 0, result.output
    assert "REDIS_URL=redis://custom:6380/2" in env_path.read_text(
        encoding="utf-8"
    )


def test_make_queue_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)
    env_before = (project / ".env").read_text(encoding="utf-8")
    example_before = (project / ".env.example").read_text(encoding="utf-8")

    result = runner.invoke(
        app,
        ["make:queue", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "src" / "core" / "queue.py").exists()
    assert not (project / "src" / "worker.py").exists()
    assert not (project / "tests" / "test_queue.py").exists()
    assert (project / ".env").read_text(encoding="utf-8") == env_before
    assert (project / ".env.example").read_text(encoding="utf-8") == example_before


def test_make_queue_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:queue", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_queue_install_runs_uv_add_arq(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(make_queue.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        make_queue,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    make_queue._install_queue_dependency(
        tmp_path,
        install=True,
        dry_run=False,
    )

    assert calls == [["/usr/bin/uv", "add", "arq"]]


def test_make_queue_install_can_be_skipped(tmp_path):
    calls = []

    make_queue._install_queue_dependency(
        tmp_path,
        install=False,
        dry_run=False,
    )

    assert calls == []


def test_make_queue_install_requires_uv(tmp_path, monkeypatch):
    monkeypatch.setattr(make_queue.shutil, "which", lambda name: None)

    with pytest.raises(CliError):
        make_queue._install_queue_dependency(
            tmp_path,
            install=True,
            dry_run=False,
        )

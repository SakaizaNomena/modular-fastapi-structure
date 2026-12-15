import pytest
from typer.testing import CliRunner

from modular_api_cli.commands import make_upload
from modular_api_cli.main import app
from modular_api_cli.support import CliError

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_upload_generates_local_storage(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:upload", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 0, result.output
    assert (project / "src" / "core" / "storage.py").is_file()
    assert (project / "tests" / "test_storage.py").is_file()
    assert "Upload service generated." in result.output
    assert "UPLOAD_BACKEND=local" in result.output
    assert "app.mount" in result.output

    env = (project / ".env").read_text(encoding="utf-8")
    example = (project / ".env.example").read_text(encoding="utf-8")
    gitignore = (project / ".gitignore").read_text(encoding="utf-8")

    for key in (
        "UPLOAD_BACKEND",
        "UPLOAD_DIR",
        "UPLOAD_BASE_URL",
        "UPLOAD_MAX_SIZE_MB",
        "UPLOAD_ALLOWED_EXTENSIONS",
    ):
        assert f"{key}=" in env
        assert f"{key}=" in example

    assert "UPLOAD_BACKEND=local" in env
    assert "S3_BUCKET=" not in env
    assert "uploads/" in gitignore


def test_make_upload_generates_s3_config(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:upload",
            "--path",
            str(project),
            "--backend",
            "s3",
            "--no-install",
        ],
    )

    assert result.exit_code == 0, result.output
    assert "UPLOAD_BACKEND=s3" in result.output
    assert "uv add boto3" in result.output

    env = (project / ".env").read_text(encoding="utf-8")
    example = (project / ".env.example").read_text(encoding="utf-8")

    for key in (
        "S3_BUCKET",
        "S3_REGION",
        "S3_ENDPOINT_URL",
        "S3_ACCESS_KEY_ID",
        "S3_SECRET_ACCESS_KEY",
        "S3_PUBLIC_URL",
    ):
        assert f"{key}=" in env
        assert f"{key}=" in example

    assert "S3_SECRET_ACCESS_KEY=change-me" in example
    assert "uploads/" not in (project / ".gitignore").read_text(encoding="utf-8")


def test_make_upload_refuses_existing(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:upload", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Upload service is already generated" in result.output
    assert "use --force" in result.output


def test_make_upload_preserves_env_values(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:upload", "--path", str(project), "--no-install"]

    assert runner.invoke(app, args).exit_code == 0
    env_path = project / ".env"
    env_path.write_text(
        env_path.read_text(encoding="utf-8").replace(
            "UPLOAD_DIR=./uploads",
            "UPLOAD_DIR=./custom",
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, [*args, "--force"])

    assert result.exit_code == 0, result.output
    assert "UPLOAD_DIR=./custom" in env_path.read_text(encoding="utf-8")


def test_make_upload_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)
    env_before = (project / ".env").read_text(encoding="utf-8")
    gitignore_before = (project / ".gitignore").read_text(encoding="utf-8")

    result = runner.invoke(
        app,
        ["make:upload", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "src" / "core" / "storage.py").exists()
    assert not (project / "tests" / "test_storage.py").exists()
    assert (project / ".env").read_text(encoding="utf-8") == env_before
    assert (project / ".gitignore").read_text(encoding="utf-8") == gitignore_before


def test_make_upload_rejects_invalid_backend(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:upload", "--path", str(project), "--backend", "ftp"],
    )

    assert result.exit_code == 1
    assert "Backend must be either 'local' or 's3'" in result.output


def test_make_upload_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:upload", "--path", str(project), "--no-install"],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_upload_install_runs_uv_add_boto3(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(make_upload.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        make_upload,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    make_upload._install_upload_dependency(
        tmp_path,
        backend="s3",
        install=True,
        dry_run=False,
    )

    assert calls == [["/usr/bin/uv", "add", "boto3"]]


def test_make_upload_local_install_skips_dependency(tmp_path):
    calls = []

    make_upload._install_upload_dependency(
        tmp_path,
        backend="local",
        install=True,
        dry_run=False,
    )

    assert calls == []


def test_make_upload_install_can_be_skipped(tmp_path):
    calls = []

    make_upload._install_upload_dependency(
        tmp_path,
        backend="s3",
        install=False,
        dry_run=False,
    )

    assert calls == []


def test_make_upload_install_requires_uv(tmp_path, monkeypatch):
    monkeypatch.setattr(make_upload.shutil, "which", lambda name: None)

    with pytest.raises(CliError):
        make_upload._install_upload_dependency(
            tmp_path,
            backend="s3",
            install=True,
            dry_run=False,
        )

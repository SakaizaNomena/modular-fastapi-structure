from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    target = tmp_path / "demo"
    result = runner.invoke(app, ["init", str(target)])
    assert result.exit_code == 0, result.output
    return target


def _strip_tooling(project):
    pyproject = project / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    text = text.split("\n[tool.ruff]", 1)[0]
    text = text.replace('    "pre-commit>=4.3.0",\n', "")
    text = text.replace('    "ruff>=0.14.0",\n', "")
    pyproject.write_text(text.rstrip() + "\n", encoding="utf-8")
    (project / "README.md").unlink()
    (project / ".pre-commit-config.yaml").unlink()


def test_upgrade_adds_missing_tooling(tmp_path):
    project = _init_project(tmp_path)
    _strip_tooling(project)

    result = runner.invoke(app, ["upgrade", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert "Project tooling updated." in result.output
    assert (project / "README.md").is_file()
    assert (project / ".pre-commit-config.yaml").is_file()

    pyproject = (project / "pyproject.toml").read_text(encoding="utf-8")
    assert '"pre-commit>=4.3.0"' in pyproject
    assert '"ruff>=0.14.0"' in pyproject
    assert 'select = ["E4", "E7", "E9", "F"]' in pyproject
    assert '"tests/conftest.py" = ["E402"]' in pyproject
    assert pyproject.count("dev = [") == 1
    assert pyproject.count('"ruff>=0.14.0"') == 1


def test_upgrade_updates_inline_dev_group(tmp_path):
    project = _init_project(tmp_path)
    (project / "pyproject.toml").write_text(
        "\n".join(
            [
                "[project]",
                'name = "demo"',
                'version = "0.1.0"',
                "",
                "[dependency-groups]",
                'dev = ["pytest>=9.2.0"]',
                "",
            ]
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["upgrade", "--path", str(project)])

    assert result.exit_code == 0, result.output
    pyproject = (project / "pyproject.toml").read_text(encoding="utf-8")
    assert (
        'dev = ["pytest>=9.2.0", "pre-commit>=4.3.0", "ruff>=0.14.0"]'
        in pyproject
    )
    assert "[tool.ruff]" in pyproject


def test_upgrade_adds_dev_group_when_missing(tmp_path):
    project = _init_project(tmp_path)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["upgrade", "--path", str(project)])

    assert result.exit_code == 0, result.output
    pyproject = (project / "pyproject.toml").read_text(encoding="utf-8")
    assert "[dependency-groups]" in pyproject
    assert "dev = [" in pyproject
    assert '"pre-commit>=4.3.0"' in pyproject
    assert '"ruff>=0.14.0"' in pyproject


def test_upgrade_keeps_custom_tooling_files(tmp_path):
    project = _init_project(tmp_path)
    (project / "README.md").write_text("custom readme\n", encoding="utf-8")
    (project / ".pre-commit-config.yaml").write_text(
        "custom precommit\n",
        encoding="utf-8",
    )

    result = runner.invoke(app, ["upgrade", "--path", str(project)])

    assert result.exit_code == 0, result.output
    assert "already up to date" in result.output
    assert (project / "README.md").read_text(encoding="utf-8") == "custom readme\n"
    assert (
        project / ".pre-commit-config.yaml"
    ).read_text(encoding="utf-8") == "custom precommit\n"


def test_upgrade_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)
    _strip_tooling(project)
    pyproject = project / "pyproject.toml"
    before = pyproject.read_text(encoding="utf-8")

    result = runner.invoke(
        app,
        ["upgrade", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert "[dry-run]" in result.output
    assert not (project / "README.md").exists()
    assert not (project / ".pre-commit-config.yaml").exists()
    assert pyproject.read_text(encoding="utf-8") == before


def test_upgrade_requires_initialized_project(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["upgrade", "--path", str(project)])

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output

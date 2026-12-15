from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_seed_generates_files(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:seed", "--path", str(project)],
    )

    assert result.exit_code == 0, result.output
    assert (project / "src" / "database" / "seed.py").is_file()
    assert (project / "tests" / "test_seed.py").is_file()
    assert "Seed script generated." in result.output
    assert "python -m src.database.seed" in result.output


def test_make_seed_refuses_existing(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:seed", "--path", str(project)]

    assert runner.invoke(app, args).exit_code == 0

    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "Seed script is already generated" in result.output
    assert "use --force" in result.output


def test_make_seed_force_overwrites(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:seed", "--path", str(project)]

    assert runner.invoke(app, args).exit_code == 0
    seed_path = project / "src" / "database" / "seed.py"
    seed_path.write_text("custom\n", encoding="utf-8")

    result = runner.invoke(app, [*args, "--force"])

    assert result.exit_code == 0, result.output
    assert "def seed_database" in seed_path.read_text(encoding="utf-8")


def test_make_seed_dry_run_writes_nothing(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        ["make:seed", "--path", str(project), "--dry-run"],
    )

    assert result.exit_code == 0, result.output
    assert not (project / "src" / "database" / "seed.py").exists()
    assert not (project / "tests" / "test_seed.py").exists()


def test_make_seed_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["make:seed", "--path", str(project)],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_seed_requires_database_config(tmp_path):
    project = _init_project(tmp_path)
    (project / "alembic.ini").unlink()

    result = runner.invoke(
        app,
        ["make:seed", "--path", str(project)],
    )

    assert result.exit_code == 1
    assert "Database is not configured" in result.output
    assert "modular make:db" in result.output

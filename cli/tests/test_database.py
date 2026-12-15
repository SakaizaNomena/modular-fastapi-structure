import pytest

from modular_api_cli import database
from modular_api_cli.support import CliError


def test_install_database_uses_extra(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n'
        '[project.optional-dependencies]\npostgres = ["asyncpg"]\n',
        encoding="utf-8",
    )
    calls = []

    monkeypatch.setattr(database.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        database,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    database.install_database(
        tmp_path,
        database.DATABASES["postgres"],
        install=True,
    )

    assert calls == [["/usr/bin/uv", "sync", "--extra", "postgres"]]


def test_install_database_uses_sync_for_sqlite(tmp_path, monkeypatch):
    calls = []

    monkeypatch.setattr(database.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        database,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    database.install_database(
        tmp_path,
        database.DATABASES["sqlite"],
        install=True,
    )

    assert calls == [["/usr/bin/uv", "sync"]]


def test_install_database_adds_missing_extra(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )
    calls = []

    monkeypatch.setattr(database.shutil, "which", lambda name: "/usr/bin/uv")
    monkeypatch.setattr(
        database,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    database.install_database(
        tmp_path,
        database.DATABASES["mssql"],
        install=True,
    )

    assert calls == [
        ["/usr/bin/uv", "add", "--optional", "mssql", "aioodbc"]
    ]


def test_install_database_requires_uv(tmp_path, monkeypatch):
    monkeypatch.setattr(database.shutil, "which", lambda name: None)

    with pytest.raises(CliError):
        database.install_database(
            tmp_path,
            database.DATABASES["sqlite"],
            install=True,
        )


def test_install_database_can_be_skipped(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(
        database,
        "run_in_project",
        lambda root, args: calls.append(args),
    )

    database.install_database(
        tmp_path,
        database.DATABASES["postgres"],
        install=False,
    )

    assert calls == []

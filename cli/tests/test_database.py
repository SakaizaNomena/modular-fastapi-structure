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


def test_parse_mouse_click_only_accepts_left_button_press():
    assert database._parse_mouse_click("ESC[<0;12;4M") == (12, 4)
    assert database._parse_mouse_click("ESC[<0;12;4m") is None
    assert database._parse_mouse_click("ESC[<64;12;4M") is None
    assert database._parse_mouse_click("ESC[<2;12;4M") is None


def test_option_index_for_mouse_row():
    assert database._option_index_for_row(2, 8, 6) == 0
    assert database._option_index_for_row(4, 8, 6) == 2
    assert database._option_index_for_row(7, 8, 6) == 5
    assert database._option_index_for_row(8, 8, 6) is None
    assert database._option_index_for_row(1, 8, 6) is None


def test_menu_render_uses_crlf_in_raw_mode(capsys):
    options = tuple(database.DATABASES.values())

    database._render_database_menu(options)

    output = capsys.readouterr().out
    assert "\r\n" in output
    assert "\n" not in output.replace("\r\n", "")

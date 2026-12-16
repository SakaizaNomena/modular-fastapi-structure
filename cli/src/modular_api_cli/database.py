from __future__ import annotations

import os
import select
import shutil
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import typer

from modular_api_cli.support import CliError, run_in_project


@dataclass(frozen=True)
class DatabaseOption:
    key: str
    label: str
    url: str
    package: str | None = None
    extra: str | None = None


DATABASES = {
    "sqlite": DatabaseOption(
        key="sqlite",
        label="SQLite",
        url="sqlite+aiosqlite:///./database.db",
    ),
    "postgres": DatabaseOption(
        key="postgres",
        label="PostgreSQL",
        url="postgresql+asyncpg://user:password@localhost:5432/dbname",
        package="asyncpg",
        extra="postgres",
    ),
    "mysql": DatabaseOption(
        key="mysql",
        label="MySQL",
        url="mysql+aiomysql://user:password@localhost:3306/dbname",
        package="aiomysql",
        extra="mysql",
    ),
    "mariadb": DatabaseOption(
        key="mariadb",
        label="MariaDB",
        url="mariadb+aiomysql://user:password@localhost:3306/dbname",
        package="aiomysql",
        extra="mysql",
    ),
    "mssql": DatabaseOption(
        key="mssql",
        label="Microsoft SQL Server",
        url=(
            "mssql+aioodbc://user:password@localhost:1433/dbname"
            "?driver=ODBC+Driver+18+for+SQL+Server"
        ),
        package="aioodbc",
        extra="mssql",
    ),
    "oracle": DatabaseOption(
        key="oracle",
        label="Oracle",
        url=(
            "oracle+oracledb://user:password@localhost:1521/"
            "?service_name=dbname"
        ),
        package="oracledb",
        extra="oracle",
    ),
}

DB_KEYS = tuple(DATABASES)


def resolve_database(
    value: str | None,
    *,
    interactive: bool | None,
) -> tuple[DatabaseOption, bool]:
    if value:
        key = value.strip().lower()
        option = DATABASES.get(key)

        if option is None:
            raise CliError(
                f"Unknown database '{value}' "
                f"(allowed: {', '.join(DB_KEYS)})"
            )

        return option, False

    should_prompt = (
        interactive if interactive is not None else sys.stdin.isatty()
    )

    if not should_prompt:
        return DATABASES["sqlite"], False

    return _prompt_database(), True


def _can_use_menu() -> bool:
    return (
        os.name == "posix"
        and sys.stdin.isatty()
        and sys.stdout.isatty()
        and hasattr(sys.stdin, "fileno")
        and hasattr(sys.stdout, "fileno")
    )


def _choice_from_text(
    raw: str,
    options: tuple[DatabaseOption, ...],
) -> DatabaseOption | None:
    value = raw.strip().lower()

    if value.isdigit():
        position = int(value)

        if 0 <= position < len(options):
            return options[position]

        return None

    option = DATABASES.get(value)

    if option is not None:
        return option

    for candidate in options:
        if value == candidate.label.lower():
            return candidate

    return None


def _choice_error(raw: str, options: tuple[DatabaseOption, ...]) -> str:
    value = raw.strip()

    if value.isdigit():
        return (
            f'Invalid database "{value}". Choose an index between '
            f"0 and {len(options) - 1}."
        )

    return (
        f'Invalid database "{value}". Choose one of: '
        + ", ".join(f"{i}={o.key}" for i, o in enumerate(options))
    )


def _prompt_database() -> DatabaseOption:
    if _can_use_menu():
        return _database_menu()

    return _prompt_database_text()


def _prompt_database_text() -> DatabaseOption:
    options = tuple(DATABASES.values())
    default = options[0]
    typer.echo(
        typer.style(" Select a database ", fg=typer.colors.GREEN, bold=True)
        + f"[{typer.style(default.key, fg=typer.colors.YELLOW)}]:"
    )

    for index, option in enumerate(options):
        typer.echo(
            "  "
            + typer.style(
                f"[{index}] {option.label} ({option.key})",
                fg=typer.colors.YELLOW,
            )
        )

    while True:
        raw = typer.prompt(
            "",
            default="0",
            show_default=False,
            prompt_suffix=" > ",
        )
        option = _choice_from_text(raw, options)

        if option is not None:
            return option

        typer.secho(
            _choice_error(raw, options),
            fg=typer.colors.RED,
            err=True,
        )


def _read_key(fd: int, timeout: float | None = None) -> str | None:
    if timeout is not None:
        ready, _, _ = select.select([fd], [], [], timeout)

        if not ready:
            return None

    data = os.read(fd, 1)

    if not data:
        return ""

    if data != b"\x1b":
        return data.decode(errors="ignore")

    sequence = b""

    while True:
        ready, _, _ = select.select([fd], [], [], 0.05)

        if not ready:
            break

        byte = os.read(fd, 1)

        if not byte:
            break

        sequence += byte

        if len(sequence) == 1:
            if byte not in (b"[", b"O"):
                break

            continue

        if sequence.startswith(b"["):
            if 0x40 <= byte[0] <= 0x7E:
                break
        elif sequence.startswith(b"O"):
            break

    return "ESC" + sequence.decode(errors="ignore")


def _query_prompt_row(fd: int) -> int | None:
    sys.stdout.write("\x1b[6n")
    sys.stdout.flush()
    response = _read_key(fd, timeout=0.5)

    if not response or not response.startswith("ESC[") or not response.endswith("R"):
        return None

    body = response[4:-1]

    try:
        row, _ = body.split(";", 1)
        return int(row)
    except ValueError:
        return None


def _parse_mouse_click(sequence: str) -> tuple[int, int] | None:
    if not sequence.startswith("ESC[<") or not sequence.endswith("M"):
        return None

    parts = sequence[5:-1].split(";")

    if len(parts) != 3:
        return None

    try:
        code, x, y = (int(part) for part in parts)
    except ValueError:
        return None

    if (code & 3) != 0 or (code & 32) != 0 or (code & 64) != 0:
        return None

    return x, y


def _option_index_for_row(
    row: int,
    prompt_row: int,
    count: int,
) -> int | None:
    top = prompt_row - count

    if top <= row < prompt_row:
        return row - top

    return None


def _render_database_menu(options: tuple[DatabaseOption, ...]) -> None:
    default = options[0]
    lines = [
        "\x1b[1;32m Select a database \x1b[0m"
        f"[\x1b[33m{default.key}\x1b[0m]:"
    ]

    for position, option in enumerate(options):
        lines.append(
            "  \x1b[33m"
            f"[{position}] {option.label} ({option.key})"
            "\x1b[0m"
        )

    sys.stdout.write("\r\n".join(lines) + "\r\n")
    sys.stdout.write(" > ")
    sys.stdout.flush()


def _draw_prompt_line(typed: str) -> None:
    sys.stdout.write(f"\r\x1b[2K > {typed}")
    sys.stdout.flush()


def _database_menu() -> DatabaseOption:
    import termios
    import tty

    options = tuple(DATABASES.values())
    typed = ""
    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)

    try:
        tty.setraw(fd)
        sys.stdout.write("\x1b[?1000h\x1b[?1006h")
        _render_database_menu(options)
        prompt_row = _query_prompt_row(fd)

        while True:
            key = _read_key(fd)

            if key is None:
                continue

            if key in ("\r", "\n", ""):
                if not typed.strip():
                    selected = options[0]
                    sys.stdout.write(selected.key + "\r\n")
                    sys.stdout.flush()
                    return selected

                selected = _choice_from_text(typed, options)

                if selected is None:
                    sys.stdout.write(
                        "\r\n\x1b[31m"
                        + _choice_error(typed, options)
                        + "\x1b[0m\r\n > "
                    )
                    sys.stdout.flush()
                    typed = ""
                    continue

                sys.stdout.write("\r\n")
                sys.stdout.flush()
                return selected

            if key in ("\x7f", "\b"):
                if typed:
                    typed = typed[:-1]
                    _draw_prompt_line(typed)

                continue

            if key in ("\x03", "\x04"):
                raise KeyboardInterrupt

            if key.startswith("ESC[<"):
                click = _parse_mouse_click(key)

                if click is not None and prompt_row is not None:
                    _, row = click
                    position = _option_index_for_row(
                        row,
                        prompt_row,
                        len(options),
                    )

                    if position is not None:
                        selected = options[position]
                        sys.stdout.write(
                            f"\r\x1b[2K > {selected.key}\r\n"
                        )
                        sys.stdout.flush()
                        return selected

                continue

            if len(key) == 1 and key.isprintable():
                typed += key
                _draw_prompt_line(typed)

    finally:
        sys.stdout.write("\x1b[?1006l\x1b[?1000l\x1b[?25h")
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


def database_for_url(url: str) -> DatabaseOption | None:
    for option in DATABASES.values():
        prefix = option.url.split("://", 1)[0] + "://"

        if url.startswith(prefix):
            return option

    return None


def database_hints(active_key: str) -> str:
    lines: list[str] = []

    for key, option in DATABASES.items():
        if key == active_key:
            continue

        lines.append(f"# {option.label}")
        lines.append(f"# DATABASE_URL={option.url}")
        lines.append("")

    return "\n".join(lines).rstrip()


def _optional_extra_exists(root: Path, extra: str) -> bool:
    path = root / "pyproject.toml"

    if not path.is_file():
        return False

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError:
        return False

    extras = data.get("project", {}).get("optional-dependencies", {})
    return extra in extras


def install_database(
    root: Path,
    option: DatabaseOption,
    *,
    install: bool,
    dry_run: bool = False,
) -> None:
    if not install:
        return

    uv = shutil.which("uv")
    command = uv or "uv"
    args: list[str]

    if option.extra is None:
        args = [command, "sync"]
    elif _optional_extra_exists(root, option.extra):
        args = [command, "sync", "--extra", option.extra]
    else:
        args = [
            command,
            "add",
            "--optional",
            option.extra,
            option.package or "",
        ]

    if dry_run:
        typer.secho(
            f"[dry-run] $ {' '.join(args)}",
            fg=typer.colors.CYAN,
        )
        return

    if uv is None:
        raise CliError(
            "uv was not found; install uv or run the dependency command manually"
        )

    typer.secho(
        f"Installing {option.label} dependencies...",
        fg=typer.colors.BLUE,
    )
    run_in_project(root, args)

from __future__ import annotations

import sys
from dataclasses import dataclass

import typer

from modular_api_cli.database import (
    _can_use_menu,
    _draw_prompt_line,
    _option_index_for_row,
    _parse_mouse_click,
    _query_prompt_row,
    _read_key,
)


@dataclass(frozen=True)
class MenuChoice:
    key: str
    label: str
    aliases: tuple[str, ...] = ()


def _choice_from_text(
    raw: str,
    choices: tuple[MenuChoice, ...],
) -> MenuChoice | None:
    value = raw.strip().lower()

    if value.isdigit():
        position = int(value)

        if 0 <= position < len(choices):
            return choices[position]

        return None

    for choice in choices:
        names = (choice.key, choice.label, *choice.aliases)

        if any(value == name.strip().lower() for name in names):
            return choice

    return None


def _choice_error(raw: str, choices: tuple[MenuChoice, ...]) -> str:
    value = raw.strip()

    if value.isdigit():
        return (
            f'Invalid choice "{value}". Choose an index between '
            f"0 and {len(choices) - 1}."
        )

    return (
        f'Invalid choice "{value}". Choose one of: '
        + ", ".join(
            f"{index}={choice.key}"
            for index, choice in enumerate(choices)
        )
    )


def _render_menu(
    title: str,
    choices: tuple[MenuChoice, ...],
) -> None:
    lines = [
        "  \x1b[33m"
        f"[{position}] {choice.label}"
        "\x1b[0m"
        for position, choice in enumerate(choices)
    ]
    sys.stdout.write(
        "\x1b[1;32m "
        + title
        + " \x1b[0m\r\n"
        + "\r\n".join(lines)
        + "\r\n"
    )
    sys.stdout.write(" > ")
    sys.stdout.flush()


def _raw_menu(
    title: str,
    choices: tuple[MenuChoice, ...],
    default: MenuChoice,
) -> str:
    import termios
    import tty

    typed = ""
    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)

    try:
        tty.setraw(fd)
        sys.stdout.write("\x1b[?1000h\x1b[?1006h")
        _render_menu(title, choices)
        prompt_row = _query_prompt_row(fd)

        while True:
            key = _read_key(fd)

            if key is None:
                continue

            if key in ("\r", "\n", ""):
                if not typed.strip():
                    selected = default
                    sys.stdout.write(selected.key + "\r\n")
                    sys.stdout.flush()
                    return selected.key

                selected = _choice_from_text(typed, choices)

                if selected is None:
                    sys.stdout.write(
                        "\r\n\x1b[31m"
                        + _choice_error(typed, choices)
                        + "\x1b[0m\r\n > "
                    )
                    sys.stdout.flush()
                    typed = ""
                    continue

                sys.stdout.write("\r\n")
                sys.stdout.flush()
                return selected.key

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
                        len(choices),
                    )

                    if position is not None:
                        selected = choices[position]
                        sys.stdout.write(
                            f"\r\x1b[2K > {selected.key}\r\n"
                        )
                        sys.stdout.flush()
                        return selected.key

                continue

            if len(key) == 1 and key.isprintable():
                typed += key
                _draw_prompt_line(typed)

    finally:
        sys.stdout.write("\x1b[?1006l\x1b[?1000l\x1b[?25h")
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


def _text_menu(
    title: str,
    choices: tuple[MenuChoice, ...],
    default: MenuChoice,
) -> str:
    typer.echo(
        typer.style(f" {title} ", fg=typer.colors.GREEN, bold=True)
    )

    for position, choice in enumerate(choices):
        typer.echo(
            "  "
            + typer.style(
                f"[{position}] {choice.label}",
                fg=typer.colors.YELLOW,
            )
        )

    default_index = choices.index(default)

    while True:
        raw = typer.prompt(
            "",
            default=str(default_index),
            show_default=False,
            prompt_suffix=" > ",
        )
        selected = _choice_from_text(raw, choices)

        if selected is not None:
            return selected.key

        typer.secho(
            _choice_error(raw, choices),
            fg=typer.colors.RED,
            err=True,
        )


def choose_from_menu(
    title: str,
    choices: tuple[MenuChoice, ...],
    *,
    default_key: str | None = None,
) -> str:
    if not choices:
        raise ValueError("Cannot choose from an empty menu")

    default = next(
        (choice for choice in choices if choice.key == default_key),
        choices[0],
    )

    if _can_use_menu():
        return _raw_menu(title, choices, default)

    return _text_menu(title, choices, default)

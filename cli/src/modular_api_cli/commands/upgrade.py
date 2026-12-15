import tomllib
from pathlib import Path

import typer

from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_project_initialized,
    find_project_root,
    render_file,
)

DEV_DEPENDENCIES = {
    "pre-commit": "pre-commit>=4.3.0",
    "ruff": "ruff>=0.14.0",
}

RUFF_CONFIG = """
[tool.ruff]
target-version = "py312"
line-length = 88

[tool.ruff.lint]
select = ["E4", "E7", "E9", "F"]

[tool.ruff.lint.per-file-ignores]
"tests/conftest.py" = ["E402"]

[tool.ruff.format]
quote-style = "double"
""".strip()

DEPENDENCY_GROUPS_HEADER = "[dependency-groups]"


def _project_name(root: Path) -> str:
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    return data.get("project", {}).get("name") or root.name


def _dependency_name(spec: str) -> str:
    name = spec.split(";", 1)[0].strip()

    for separator in ("[", "<", ">", "=", "!", "~", " "):
        name = name.split(separator, 1)[0]

    return name.lower()


def _missing_dependencies(data: dict) -> list[str]:
    dev = data.get("dependency-groups", {}).get("dev", [])
    present = {
        _dependency_name(item)
        for item in dev
        if isinstance(item, str)
    }
    return [
        spec
        for name, spec in DEV_DEPENDENCIES.items()
        if name not in present
    ]


def _find_section(
    lines: list[str],
    header: str,
) -> tuple[int, int] | None:
    start = None

    for index, line in enumerate(lines):
        if line.strip() == header:
            start = index
            break

    if start is None:
        return None

    end = len(lines)

    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            end = index
            break

    return start, end


def _insert_dependencies(text: str, specs: list[str]) -> str:
    lines = text.splitlines()
    bounds = _find_section(lines, DEPENDENCY_GROUPS_HEADER)
    additions = [f'"{spec}",' for spec in specs]

    if bounds is None:
        block = ["", DEPENDENCY_GROUPS_HEADER, "dev = ["]
        block.extend(f"    {item}" for item in additions)
        block.extend(["]"])
        result = text.rstrip() + "\n" + "\n".join(block) + "\n"
        return result

    start, end = bounds
    dev_index = None

    for index in range(start + 1, end):
        stripped = lines[index].lstrip()

        if stripped.startswith("dev") and "=" in stripped:
            dev_index = index
            break

    if dev_index is None:
        block = ["dev = ["]
        block.extend(f"    {item}" for item in additions)
        block.extend(["]", ""])
        lines[end:end] = block
        result = "\n".join(lines)
        return result + ("\n" if text.endswith("\n") else "")

    dev_line = lines[dev_index]

    if "]" in dev_line:
        closing = dev_line.rfind("]")
        before = dev_line[:closing].rstrip()
        after = dev_line[closing + 1 :]
        addition = ", ".join(f'"{spec}"' for spec in specs)

        if before.endswith("["):
            lines[dev_index] = f"{before}{addition}]{after}"
        else:
            lines[dev_index] = f"{before}, {addition}]{after}"

        result = "\n".join(lines)
        return result + ("\n" if text.endswith("\n") else "")

    closing = None

    for index in range(dev_index + 1, end):
        if lines[index].strip().startswith("]"):
            closing = index
            break

    if closing is None:
        raise CliError("Could not update the dev dependency group")

    indent = "    "

    for index in range(dev_index + 1, closing):
        if lines[index].strip():
            indent = lines[index][: len(lines[index]) - len(lines[index].lstrip())]
            break

    lines[closing:closing] = [f"{indent}{item}" for item in additions]
    result = "\n".join(lines)
    return result + ("\n" if text.endswith("\n") else "")


def _upgrade_pyproject(root: Path, *, dry_run: bool) -> bool:
    path = root / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    updated = text
    missing = _missing_dependencies(data)

    if missing:
        updated = _insert_dependencies(updated, missing)

    if "[tool.ruff]" not in updated:
        updated = updated.rstrip() + "\n\n" + RUFF_CONFIG + "\n"

    if updated == text:
        return False

    if dry_run:
        typer.secho(f"[dry-run] update: {path}", fg=typer.colors.CYAN)
        return True

    path.write_text(updated, encoding="utf-8")
    typer.secho(f"updated: {path}", fg=typer.colors.GREEN)
    return True


def upgrade_command(
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show changes without writing them.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        writer = Writer(dry_run=dry_run)
        readme_exists = (root / "README.md").exists()
        precommit_exists = (root / ".pre-commit-config.yaml").exists()
        render_file(
            "init/.pre-commit-config.yaml",
            root / ".pre-commit-config.yaml",
            writer,
        )
        render_file(
            "init/README.md.j2",
            root / "README.md",
            writer,
            project_name=_project_name(root),
        )
        pyproject_updated = _upgrade_pyproject(root, dry_run=dry_run)
        changed = (
            not readme_exists
            or not precommit_exists
            or pyproject_updated
        )

        if not changed:
            typer.secho(
                "Project tooling is already up to date.",
                fg=typer.colors.GREEN,
            )
            return

        typer.secho("Project tooling updated.", fg=typer.colors.GREEN, bold=True)
        typer.echo("")
        typer.echo("Next steps:")
        typer.echo("  uv sync")
        typer.echo("  uv run pre-commit install")
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

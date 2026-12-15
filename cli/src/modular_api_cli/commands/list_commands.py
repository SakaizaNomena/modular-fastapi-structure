import typer

from .catalog import COMMANDS


def list_commands_command(
    examples: bool = typer.Option(
        True,
        "--examples/--no-examples",
        help="Show a usage example for each command.",
    ),
):
    width = max(len(command.name) for command in COMMANDS) + 2

    typer.secho("Available commands", fg=typer.colors.GREEN, bold=True)
    typer.echo("")

    for command in COMMANDS:
        typer.secho(
            f"  {command.name:<{width}}",
            fg=typer.colors.CYAN,
            bold=True,
            nl=False,
        )
        typer.echo(command.summary)

        if examples:
            typer.secho(
                f"  {'':<{width}}{command.example}",
                fg=typer.colors.BRIGHT_BLACK,
            )

    typer.echo("")
    typer.echo("Run 'modular <command> --help' for command details.")

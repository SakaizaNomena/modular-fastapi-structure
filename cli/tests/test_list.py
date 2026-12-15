from typer.testing import CliRunner

from modular_api_cli.commands.catalog import COMMANDS
from modular_api_cli.main import COMMAND_FUNCTIONS, app

runner = CliRunner()


def test_catalog_matches_registered_commands():
    assert set(COMMAND_FUNCTIONS) == {command.name for command in COMMANDS}


def test_list_shows_all_commands_and_examples():
    result = runner.invoke(app, ["list"])

    assert result.exit_code == 0, result.output

    for command in COMMANDS:
        assert command.name in result.output
        assert command.summary in result.output
        assert command.example in result.output

    assert "Run 'modular <command> --help' for command details." in result.output


def test_list_can_hide_examples():
    result = runner.invoke(app, ["list", "--no-examples"])

    assert result.exit_code == 0, result.output

    for command in COMMANDS:
        assert command.name in result.output
        assert command.summary in result.output

    assert "modular init my-api --db sqlite" not in result.output


def test_help_includes_command_summaries():
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0, result.output

    for command in COMMANDS:
        assert command.name in result.output

    assert "Generate a new modular FastAPI project." in result.output

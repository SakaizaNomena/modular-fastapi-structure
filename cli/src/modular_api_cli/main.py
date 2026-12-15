import typer

from modular_api_cli.commands.catalog import COMMANDS
from modular_api_cli.commands.doctor import doctor_command
from modular_api_cli.commands.init import init_command
from modular_api_cli.commands.list_commands import list_commands_command
from modular_api_cli.commands.make_admin import make_admin_command
from modular_api_cli.commands.make_auth import make_auth_command
from modular_api_cli.commands.make_cache import make_cache_command
from modular_api_cli.commands.make_db import make_db_command
from modular_api_cli.commands.make_docker import make_docker_command
from modular_api_cli.commands.make_email import make_email_command
from modular_api_cli.commands.make_migration import make_migration_command
from modular_api_cli.commands.make_module import make_module_command
from modular_api_cli.commands.make_queue import make_queue_command
from modular_api_cli.commands.make_seed import make_seed_command
from modular_api_cli.commands.make_upload import make_upload_command
from modular_api_cli.commands.migrate import migrate_command
from modular_api_cli.commands.rollback import rollback_command
from modular_api_cli.commands.upgrade import upgrade_command

app = typer.Typer(
    help="Scaffolding CLI for modular FastAPI projects.",
    no_args_is_help=True,
    add_completion=False,
)

COMMAND_FUNCTIONS = {
    "init": init_command,
    "make:db": make_db_command,
    "make:module": make_module_command,
    "make:auth": make_auth_command,
    "make:email": make_email_command,
    "make:upload": make_upload_command,
    "make:cache": make_cache_command,
    "make:docker": make_docker_command,
    "make:seed": make_seed_command,
    "make:queue": make_queue_command,
    "make:admin": make_admin_command,
    "make:migration": make_migration_command,
    "migrate": migrate_command,
    "rollback": rollback_command,
    "doctor": doctor_command,
    "upgrade": upgrade_command,
    "list": list_commands_command,
}

for command in COMMANDS:
    app.command(command.name, help=command.summary)(
        COMMAND_FUNCTIONS[command.name]
    )

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandInfo:
    name: str
    summary: str
    example: str


COMMANDS = (
    CommandInfo(
        "init",
        "Generate a new modular FastAPI project.",
        "modular init my-api --db sqlite",
    ),
    CommandInfo(
        "make:db",
        "Configure or replace SQLAlchemy and Alembic database settings.",
        "modular make:db --db postgres",
    ),
    CommandInfo(
        "make:module",
        "Generate a CRUD module with model, schema, repository and tests.",
        "modular make:module post --field title:str --field body:text?",
    ),
    CommandInfo(
        "make:auth",
        "Generate users, roles, JWT auth and the default role.",
        "modular make:auth",
    ),
    CommandInfo(
        "make:email",
        "Generate an SMTP email service and its .env settings.",
        "modular make:email",
    ),
    CommandInfo(
        "make:upload",
        "Generate a local or S3 storage service and its .env settings.",
        "modular make:upload",
    ),
    CommandInfo(
        "make:cache",
        "Generate a Redis cache service and its .env settings.",
        "modular make:cache",
    ),
    CommandInfo(
        "make:docker",
        "Generate Dockerfile, .dockerignore and docker-compose.yml.",
        "modular make:docker",
    ),
    CommandInfo(
        "make:seed",
        "Generate an idempotent demo-data seed script.",
        "modular make:seed",
    ),
    CommandInfo(
        "make:queue",
        "Generate an arq Redis queue service, worker and .env settings.",
        "modular make:queue",
    ),
    CommandInfo(
        "make:admin",
        "Create or promote an administrator user.",
        "modular make:admin",
    ),
    CommandInfo(
        "make:migration",
        "Create an Alembic migration.",
        'modular make:migration "add post module"',
    ),
    CommandInfo(
        "migrate",
        "Apply Alembic migrations.",
        "modular migrate",
    ),
    CommandInfo(
        "rollback",
        "Roll back Alembic migrations.",
        "modular rollback 1",
    ),
    CommandInfo(
        "doctor",
        "Diagnose project, database, dependencies and migrations.",
        "modular doctor",
    ),
    CommandInfo(
        "upgrade",
        "Add missing project tooling without overwriting files.",
        "modular upgrade",
    ),
    CommandInfo(
        "list",
        "List available commands with examples.",
        "modular list",
    ),
)

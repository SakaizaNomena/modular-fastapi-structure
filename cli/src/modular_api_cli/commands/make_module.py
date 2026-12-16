import re
import sys
from dataclasses import dataclass, field as dataclass_field
from pathlib import Path

import typer

from modular_api_cli.menu import MenuChoice, choose_from_menu
from modular_api_cli.naming import (
    BelongsTo,
    Field,
    ModelInfo,
    Related,
    build_field,
    inspect_module,
    inspect_module_snapshot,
    list_modules,
    model_attribute_names,
    ordered_fields,
    parse_belongs_to,
    parse_fields,
    pluralize,
    sample_payload,
    singularize,
    to_pascal,
    update_payload,
    validate_field_name,
    validate_module_name,
)
from modular_api_cli.relations import (
    apply_relationship_plan,
    plan_relationships,
)
from modular_api_cli.support import (
    CliError,
    Writer,
    ensure_database_configured,
    ensure_directory,
    ensure_project_initialized,
    find_project_root,
    project_python,
    render_file,
    run_in_project,
)

MODULE_FILES = [
    "model.py.j2",
    "entity.py.j2",
    "schema.py.j2",
    "repository.py.j2",
    "service.py.j2",
    "dependencies.py.j2",
    "router.py.j2",
]


@dataclass
class PromptedModule:
    fields: list[Field] = dataclass_field(default_factory=list)
    belongs_to: list[BelongsTo] = dataclass_field(default_factory=list)
    has_one: list[Related] = dataclass_field(default_factory=list)
    has_many: list[Related] = dataclass_field(default_factory=list)
    many_to_many: list[Related] = dataclass_field(default_factory=list)


def _prompt_relation(
    root: Path,
    module_name: str,
    singular_name: str,
    attribute: str,
    field_names: set[str],
    relationship_names: set[str],
    related_modules: set[str],
    prompted: PromptedModule,
) -> None:
    other_modules = [
        info for info in list_modules(root) if info.module != module_name
    ]

    if not other_modules:
        raise CliError(
            "No other modules available for a relation; create one first"
        )

    modules = [
        info for info in other_modules if info.module not in related_modules
    ]

    if not modules:
        raise CliError(
            "All other modules already have a relation with this module"
        )

    while attribute in field_names or attribute in relationship_names:
        typer.secho(
            f"error: name '{attribute}' is already used",
            fg=typer.colors.RED,
            err=True,
        )
        try:
            attribute = validate_field_name(
                typer.prompt("Relation attribute name").strip()
            )
        except CliError as error:
            typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)

    choices = tuple(
        MenuChoice(
            key=info.module,
            label=f"{info.module} ({info.table_name})",
            aliases=(info.table_name, info.singular),
        )
        for info in modules
    )
    target_name = choose_from_menu("Available modules", choices)
    target = next(info for info in modules if info.module == target_name)

    kind_choices = (
        MenuChoice(
            key="belongs-to",
            label=(
                "belongs-to / many-to-one "
                "(this module holds the FK)"
            ),
            aliases=("many-to-one", "many_to_one", "manytoone"),
        ),
        MenuChoice(
            key="one-to-one",
            label=(
                "one-to-one "
                "(this module holds a unique FK)"
            ),
        ),
        MenuChoice(
            key="has-one",
            label=(
                "has-one "
                "(the target holds a unique FK, inverse one-to-one)"
            ),
        ),
        MenuChoice(
            key="has-many",
            label=(
                "has-many / one-to-many "
                "(the target holds the FK)"
            ),
            aliases=("one-to-many", "one_to_many", "onetomany"),
        ),
        MenuChoice(
            key="many-to-many",
            label="many-to-many (pivot table)",
        ),
    )

    while True:
        kind = choose_from_menu(
            "Relation kind",
            kind_choices,
            default_key="belongs-to",
        )

        if kind in {"has-one", "has-many"}:
            child_fields = model_attribute_names(root, target.module)

            if f"{singular_name}_id" not in child_fields:
                typer.secho(
                    f"error: module '{target.module}' has no "
                    f"'{singular_name}_id' column; choose another kind",
                    fg=typer.colors.RED,
                    err=True,
                )
                continue

            if kind == "has-one":
                child_path = (
                    root / "src" / "modules" / target.module / "model.py"
                )
                child_source = child_path.read_text(encoding="utf-8")

                if not re.search(
                    rf"{singular_name}_id:[^\n]*unique=True", child_source
                ):
                    typer.secho(
                        f"error: module '{target.module}' must declare "
                        f"'{singular_name}_id' with unique=True for has-one",
                        fg=typer.colors.RED,
                        err=True,
                    )
                    continue

        break

    current_class = to_pascal(singular_name)
    target_display = target.class_name.removesuffix("Model")

    if kind in {"belongs-to", "many-to-one", "one-to-one"}:
        optional = typer.confirm("Nullable?", default=False)
        inverse_name = (
            singular_name
            if kind == "one-to-one"
            else pluralize(singular_name)
        )
        bidirectional = typer.confirm(
            f"Do you want to add a new property to {target_display} "
            f"to allow {target_display} to access {current_class} objects "
            f"({target_display}.{inverse_name})?",
            default=True,
        )
        prompted.belongs_to.append(
            BelongsTo(
                target=target,
                required=not optional,
                one_to_one=kind == "one-to-one",
                attribute=attribute,
                bidirectional=bidirectional,
            )
        )
    elif kind == "has-one":
        inverse_name = singular_name
        bidirectional = typer.confirm(
            f"Do you want to add a new property to {target_display} "
            f"to allow {target_display} to access {current_class} objects "
            f"({target_display}.{inverse_name})?",
            default=True,
        )
        prompted.has_one.append(
            Related(
                target=target,
                attribute=attribute,
                bidirectional=bidirectional,
            )
        )
    elif kind == "has-many":
        inverse_name = singular_name
        bidirectional = typer.confirm(
            f"Do you want to add a new property to {target_display} "
            f"to allow {target_display} to access {current_class} objects "
            f"({target_display}.{inverse_name})?",
            default=True,
        )
        prompted.has_many.append(
            Related(
                target=target,
                attribute=attribute,
                bidirectional=bidirectional,
            )
        )
    else:
        inverse_name = pluralize(singular_name)
        bidirectional = typer.confirm(
            f"Do you want to add a new property to {target_display} "
            f"to allow {target_display} to access {current_class} objects "
            f"({target_display}.{inverse_name})?",
            default=True,
        )
        prompted.many_to_many.append(
            Related(
                target=target,
                attribute=attribute,
                bidirectional=bidirectional,
            )
        )

    relationship_names.add(attribute)
    related_modules.add(target.module)


def _prompt_module(
    root: Path,
    module_name: str,
    singular_name: str,
) -> PromptedModule:
    prompted = PromptedModule()
    field_names: set[str] = set()
    relationship_names: set[str] = set()
    related_modules: set[str] = {module_name}
    type_choices = tuple(
        MenuChoice(
            key=name,
            label=description,
        )
        for name, description in (
            ("str", "str (short text, String default 255)"),
            ("text", "text (long text)"),
            ("int", "int (integer)"),
            ("float", "float (floating number)"),
            ("bool", "bool (boolean)"),
            ("date", "date"),
            ("datetime", "datetime (date and time)"),
            ("uuid", "uuid"),
            ("decimal", "decimal (fixed precision number)"),
            ("json", "json"),
            ("enum", "enum (choices, Literal)"),
            ("relation", "relation (link to another module)"),
        )
    )

    typer.echo(
        "Define the module columns and relations "
        "(leave the name empty to finish)."
    )

    while True:
        raw_name = typer.prompt(
            "Column or relation name", default="", show_default=False
        ).strip()

        if not raw_name:
            break

        try:
            name = validate_field_name(raw_name)

            if name in field_names or name in relationship_names:
                raise CliError(f"Duplicate name '{name}'")
        except CliError as error:
            typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
            continue

        raw_type = choose_from_menu(
            "Type",
            type_choices,
            default_key="str",
        )

        if raw_type == "relation":
            _prompt_relation(
                root,
                module_name,
                singular_name,
                name,
                field_names,
                relationship_names,
                related_modules,
                prompted,
            )
            continue

        length: int | None = None

        if raw_type == "str":
            length = typer.prompt("Length", default=255, type=int)

            while length < 1:
                typer.secho(
                    "error: Length must be a positive integer",
                    fg=typer.colors.RED,
                    err=True,
                )
                length = typer.prompt("Length", default=255, type=int)

        optional = typer.confirm("Nullable?", default=False)

        prompted.fields.append(
            build_field(name, raw_type, optional=optional, length=length)
        )
        field_names.add(name)

    return prompted


def _resolve_relation_target(
    root: Path,
    raw: str,
    module_name: str,
) -> ModelInfo:
    name = validate_module_name(raw)

    if name in {
        module_name,
        singularize(module_name),
        pluralize(singularize(module_name)),
    }:
        raise CliError(f"Module '{module_name}' cannot relate to itself")

    by_name: dict[str, ModelInfo] = {}

    for info in list_modules(root):
        by_name.setdefault(info.module, info)
        by_name.setdefault(info.table_name, info)
        by_name.setdefault(info.singular, info)

    target = by_name.get(name)

    if target is None:
        target = inspect_module(root, name)

    if target.module == module_name:
        raise CliError(f"Module '{module_name}' cannot relate to itself")

    return target


def _relation_targets(
    root: Path,
    values: list[str],
    module_name: str,
    seen_relations: set[str],
) -> list[ModelInfo]:
    targets: list[ModelInfo] = []

    for raw in values:
        target = _resolve_relation_target(root, raw, module_name)

        if target.module in seen_relations:
            raise CliError(
                f"Duplicate relation to module '{target.module}'"
            )

        seen_relations.add(target.module)
        targets.append(target)

    return targets


def make_module_command(
    name: str = typer.Argument(..., help="Module name in snake_case (e.g. post)."),
    field: list[str] = typer.Option(
        [],
        "--field",
        "-f",
        help=(
            "Field definition name:type (repeatable, append '?' for nullable, "
            "e.g. title:str(120)?)."
        ),
    ),
    interactive: bool | None = typer.Option(
        None,
        "--interactive/--no-interaction",
        help=(
            "Force or disable the interactive wizard (columns and relations). "
            "It is enabled automatically in a terminal when no field or "
            "relation option is given."
        ),
    ),
    belongs_to: list[str] = typer.Option(
        [],
        "--belongs-to",
        "-b",
        help=(
            "Many-to-one relation target (repeatable). Modes: "
            "target, target:required, target:one-to-one, "
            "target:required-one-to-one."
        ),
    ),
    has_one: list[str] = typer.Option(
        [],
        "--has-one",
        help="One-to-one relation; the target module must have a unique FK.",
    ),
    has_many: list[str] = typer.Option(
        [],
        "--has-many",
        help="One-to-many relation; the target module must have a FK.",
    ),
    many_to_many: list[str] = typer.Option(
        [],
        "--many-to-many",
        help="Many-to-many relation target (creates an association table).",
    ),
    path: Path = typer.Option(
        Path("."),
        "--path",
        "-p",
        help="Project directory (defaults to the current directory).",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="Overwrite existing module files.",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show files that would be generated without writing them.",
    ),
    migrate: bool = typer.Option(
        True,
        "--migrate/--no-migrate",
        help="Autogenerate and apply the Alembic migration.",
    ),
):
    try:
        root = find_project_root(path)
        ensure_project_initialized(root)
        ensure_database_configured(root)
        module_name = validate_module_name(name)
        singular_name = singularize(module_name)
        class_name = to_pascal(singular_name)
        table_name = pluralize(singular_name)
        module_dir = root / "src" / "modules" / module_name
        module_exists = module_dir.exists() and any(module_dir.iterdir())
        update_mode = module_exists and not force
        snapshot = (
            inspect_module_snapshot(root, module_name)
            if update_mode
            else None
        )

        relation_flags = bool(belongs_to or has_one or has_many or many_to_many)

        if interactive and (field or relation_flags):
            raise CliError(
                "--interactive cannot be combined with --field "
                "or relation options"
            )

        should_prompt = (
            interactive
            if interactive is not None
            else not field and not relation_flags and sys.stdin.isatty()
        )

        if should_prompt:
            prompted = _prompt_module(root, module_name, singular_name)
            new_fields = ordered_fields(prompted.fields)
            new_belongs_to = prompted.belongs_to
            new_has_one = prompted.has_one
            new_has_many = prompted.has_many
            new_many_to_many = prompted.many_to_many
        else:
            new_fields = ordered_fields(parse_fields(field))
            seen_relations = {module_name}
            new_belongs_to: list[BelongsTo] = []

            for raw in belongs_to:
                target_name, required, one_to_one = parse_belongs_to(raw)
                target = _resolve_relation_target(
                    root, target_name, module_name
                )

                if target.module in seen_relations:
                    raise CliError(
                        f"Duplicate relation to module '{target.module}'"
                    )

                seen_relations.add(target.module)
                new_belongs_to.append(
                    BelongsTo(
                        target=target,
                        required=required,
                        one_to_one=one_to_one,
                    )
                )

            def resolve_relations(
                values: list[str], *, plural_name: bool
            ) -> list[Related]:
                infos: list[Related] = []

                for target in _relation_targets(
                    root, values, module_name, seen_relations
                ):
                    attribute = (
                        pluralize(target.singular)
                        if plural_name
                        else target.singular
                    )
                    infos.append(Related(target=target, attribute=attribute))

                return infos

            new_has_one = resolve_relations(has_one, plural_name=False)
            new_has_many = resolve_relations(has_many, plural_name=True)
            new_many_to_many = resolve_relations(
                many_to_many, plural_name=True
            )

        if update_mode:
            assert snapshot is not None
            fields_by_name = {
                item.name: item for item in snapshot.fields
            }
            for item in new_fields:
                fields_by_name[item.name] = item
            base_fields = ordered_fields(list(fields_by_name.values()))
            belongs_to_relations = list(snapshot.belongs_to)
            has_one_infos = list(snapshot.has_one)
            has_many_infos = list(snapshot.has_many)
            many_to_many_infos = list(snapshot.many_to_many)

            def replace_relation(container, relation) -> None:
                for existing in (
                    belongs_to_relations,
                    has_one_infos,
                    has_many_infos,
                    many_to_many_infos,
                ):
                    existing[:] = [
                        item
                        for item in existing
                        if item.target.module != relation.target.module
                    ]
                container.append(relation)

            for relation in new_belongs_to:
                replace_relation(belongs_to_relations, relation)
            for relation in new_has_one:
                replace_relation(has_one_infos, relation)
            for relation in new_has_many:
                replace_relation(has_many_infos, relation)
            for relation in new_many_to_many:
                replace_relation(many_to_many_infos, relation)
        else:
            base_fields = new_fields
            belongs_to_relations = new_belongs_to
            has_one_infos = new_has_one
            has_many_infos = new_has_many
            many_to_many_infos = new_many_to_many

        has_date = any(item.py_type == "date" for item in base_fields)
        date_prefix = "date, " if has_date else ""

        field_names = {item.name for item in base_fields}

        for relation in belongs_to_relations:
            if relation.column in field_names:
                raise CliError(
                    f"Field '{relation.column}' conflicts with --belongs-to"
                )

        for relation in has_one_infos + has_many_infos:
            child_fields = model_attribute_names(root, relation.module)

            if f"{singular_name}_id" not in child_fields:
                raise CliError(
                    f"Module '{relation.module}' must declare "
                    f"'{singular_name}_id' before using --has-one/--has-many; "
                    "the FK lives on the target module, use --belongs-to on "
                    "the module that should hold it"
                )

        for relation in has_one_infos:
            child_path = root / "src" / "modules" / relation.module / "model.py"
            child_source = child_path.read_text(encoding="utf-8")

            if not re.search(
                rf"{singular_name}_id:[^\n]*unique=True", child_source
            ):
                raise CliError(
                    f"Module '{relation.module}' must use a unique "
                    f"'{singular_name}_id' for --has-one"
                )

        relationship_names: set[str] = set()

        def register_relationship(attribute: str) -> None:
            if attribute in field_names or attribute in relationship_names:
                raise CliError(f"Relation attribute '{attribute}' conflicts")

            relationship_names.add(attribute)

        for relation in belongs_to_relations:
            register_relationship(relation.name)

        for relation in has_one_infos:
            register_relationship(relation.name)

        for relation in has_many_infos:
            register_relationship(relation.name)

        for relation in many_to_many_infos:
            register_relationship(relation.name)

        relationship_plan = plan_relationships(
            root,
            module_name,
            singular_name,
            class_name,
            table_name,
            belongs_to_relations,
            has_one_infos,
            has_many_infos,
            many_to_many_infos,
        )

        crud_fields = ordered_fields(
            [*base_fields, *[relation.as_field() for relation in belongs_to_relations]]
        )
        query_reserved = {"offset", "limit", "search", "sort"}
        filter_fields = [
            item
            for item in crud_fields
            if item.name not in query_reserved and item.filterable
        ]
        search_fields = [
            item for item in filter_fields if item.py_type in {"str", "text"}
        ]

        def indent(lines: list[str], prefix: str = "    ") -> str:
            return "\n".join(f"{prefix}{line}" for line in lines)

        def entity_declaration(item) -> str:
            nullable = " | None" if item.optional else ""
            default = " = None" if item.optional else ""
            return f"{item.name}: {item.py_type}{nullable}{default}"

        def create_declaration(item) -> str:
            if item.default is not None:
                return f"{item.name}: {item.schema_type} = {item.default}"

            nullable = " | None = None" if item.optional else ""
            return f"{item.name}: {item.schema_type}{nullable}"

        def update_declaration(item) -> str:
            return f"{item.name}: {item.schema_type} | None = None"

        def response_declaration(item) -> str:
            nullable = " | None" if item.optional else ""
            return f"{item.name}: {item.schema_type}{nullable}"

        def model_column(item) -> str:
            args = [item.sql_type]

            if item.optional:
                args.append("nullable=True")

            if item.unique:
                args.append("unique=True")

            if item.index:
                args.append("index=True")

            if item.default is not None:
                args.append(f"default={item.default}")

            nullable = " | None" if item.optional else ""

            return (
                f"{item.name}: Mapped[{item.py_type}{nullable}]"
                f" = mapped_column({', '.join(args)})"
            )

        model_columns = indent([model_column(item) for item in base_fields])
        entity_fields = indent(
            [entity_declaration(item) for item in crud_fields]
        )
        create_fields = indent(
            [create_declaration(item) for item in crud_fields]
        ) or "    pass"
        update_fields = indent(
            [update_declaration(item) for item in crud_fields]
        ) or "    pass"
        response_fields = indent(
            [
                "id: int",
                *[response_declaration(item) for item in crud_fields],
                "created_at: datetime",
                "updated_at: datetime",
            ]
        )
        lookup_fields = indent(
            [f"{item.name}=model.{item.name}," for item in crud_fields],
            "            ",
        )
        mapping_fields = indent(
            [f"{item.name}={singular_name}.{item.name}," for item in crud_fields],
            "            ",
        )
        assignment_fields = indent(
            [f"{item.name}=data.{item.name}," for item in crud_fields],
            "            ",
        )

        relation_columns: list[str] = [
            f"    {relation.column}: Mapped[int{' | None' if not relation.required else ''}]"
            f" = mapped_column(ForeignKey(\"{relation.target.table_name}.id\","
            f" ondelete=\"{'CASCADE' if relation.required else 'SET NULL'}\")"
            f"{', nullable=True' if not relation.required else ''}"
            f"{', unique=True' if relation.one_to_one else ''})"
            for relation in belongs_to_relations
        ]
        all_model_columns = "\n".join(
            part for part in [model_columns, "\n".join(relation_columns)] if part
        )

        type_checking_targets: dict[str, str] = {}

        for relation in belongs_to_relations:
            type_checking_targets[relation.target.module] = relation.target.class_name

        for relation in has_one_infos + has_many_infos + many_to_many_infos:
            type_checking_targets[relation.module] = relation.class_name

        sqlalchemy_names = {
            item.sql_type.split("(", 1)[0] for item in base_fields
        } | {"DateTime", "func"}
        orm_names = {"Mapped", "mapped_column"}
        relationships: list[str] = []

        for relation in belongs_to_relations:
            target_type = relation.target.class_name

            if not relation.required:
                target_type = f"{target_type} | None"

            if relation.bidirectional:
                back_populates = relationship_plan.belongs_to_back[
                    relation.target.module
                ]
                expression = (
                    f'relationship(back_populates="{back_populates}")'
                )
            else:
                expression = "relationship()"
            relationships.append(
                f'    {relation.name}: Mapped["{target_type}"]'
                f" = {expression}"
            )

        owns_many_to_many_table = any(
            relation.owns_association for relation in many_to_many_infos
        )

        if belongs_to_relations or owns_many_to_many_table:
            sqlalchemy_names.add("ForeignKey")

        for relation in has_one_infos:
            if relation.bidirectional:
                back_populates = relationship_plan.has_one_back[
                    relation.module
                ]
                expression = (
                    f'relationship(back_populates="{back_populates}", '
                    f"uselist=False)"
                )
            else:
                expression = "relationship(uselist=False)"
            relationships.append(
                f'    {relation.name}: Mapped["{relation.class_name} | None"]'
                f" = {expression}"
            )

        for relation in has_many_infos:
            if relation.bidirectional:
                back_populates = relationship_plan.has_many_back[
                    relation.module
                ]
                expression = (
                    f'relationship(back_populates="{back_populates}")'
                )
            else:
                expression = "relationship()"
            relationships.append(
                f'    {relation.name}: Mapped[list["{relation.class_name}"]]'
                f" = {expression}"
            )

        association_tables: list[str] = []

        for relation in many_to_many_infos:
            association = (
                relation.association_table
                or "_".join(sorted((table_name, relation.table_name)))
            )
            if relation.owns_association:
                association_tables.append(
                    "\n".join(
                        [
                            f"{association} = Table(",
                            f'    "{association}",',
                            "    Base.metadata,",
                            f'    Column("{singular_name}_id", '
                            f'ForeignKey("{table_name}.id", ondelete="CASCADE"), '
                            f"primary_key=True),",
                            f'    Column("{relation.singular}_id", '
                            f'ForeignKey("{relation.table_name}.id", ondelete="CASCADE"), '
                            f"primary_key=True),",
                            ")",
                        ]
                    )
                )
                secondary_ref = association
            else:
                secondary_ref = f'"{association}"'

            if relation.bidirectional:
                back_populates = relationship_plan.many_to_many_back[
                    relation.module
                ]
                expression = (
                    f"relationship(secondary={secondary_ref}, "
                    f'back_populates="{back_populates}")'
                )
            else:
                expression = f"relationship(secondary={secondary_ref})"
            relationships.append(
                f'    {relation.name}: Mapped[list["{relation.class_name}"]]'
                f" = {expression}"
            )

        if owns_many_to_many_table:
            sqlalchemy_names.update({"Column", "Table"})

        if relationships:
            orm_names.add("relationship")

        uses_decimal = any(
            item.py_type == "Decimal" for item in crud_fields
        )
        uses_uuid = any(item.py_type == "UUID" for item in crud_fields)
        uses_json = any(
            item.py_type == "dict[str, Any]" for item in crud_fields
        )
        uses_enum = any(item.enum_values for item in crud_fields)
        filter_types = {item.py_type for item in filter_fields}
        filter_uses_enum = any(
            item.enum_values for item in filter_fields
        )

        type_imports = []

        if uses_decimal:
            type_imports.append("from decimal import Decimal")

        typing_imports = []

        if uses_json:
            typing_imports.append("Any")

        if typing_imports:
            type_imports.append(
                f"from typing import {', '.join(sorted(typing_imports))}"
            )

        if uses_uuid:
            type_imports.append("from uuid import UUID")

        router_type_imports = []

        if "Decimal" in filter_types:
            router_type_imports.append("from decimal import Decimal")

        if filter_uses_enum:
            router_type_imports.append("from typing import Literal")

        if "UUID" in filter_types:
            router_type_imports.append("from uuid import UUID")

        preamble_parts: list[str] = [
            f"from datetime import {date_prefix}datetime, timezone",
            *type_imports,
        ]

        if type_checking_targets:
            preamble_parts.append("from typing import TYPE_CHECKING")

        preamble_parts.append("")
        preamble_parts.append(
            f"from sqlalchemy import {', '.join(sorted(sqlalchemy_names))}"
        )
        preamble_parts.append(
            f"from sqlalchemy.orm import {', '.join(sorted(orm_names))}"
        )
        preamble_parts.append("")
        preamble_parts.append("from src.database.base import Base")

        if type_checking_targets:
            preamble_parts.append("")
            preamble_parts.append("if TYPE_CHECKING:")

            for target_module, target_class in sorted(type_checking_targets.items()):
                preamble_parts.append(
                    f"    from src.modules.{target_module}.model import {target_class}"
                )

        if association_tables:
            preamble_parts.append("")
            preamble_parts.extend("\n\n".join(association_tables).splitlines())

        skip_test = any(relation.required for relation in belongs_to_relations)

        search_terms = [
            f"{class_name}Model.{item.name}.ilike(like)"
            for item in search_fields
        ]

        if len(search_terms) == 1:
            search_condition = search_terms[0]
        elif search_terms:
            search_condition = f"or_({', '.join(search_terms)})"
        else:
            search_condition = ""

        filter_params = "\n".join(
            f'    filter_{item.name}: {item.schema_type} | None = '
            f'Query(None, alias="{item.name}"),'
            for item in filter_fields
        )
        filter_assignments = "\n".join(
            f'            "{item.name}": filter_{item.name},'
            for item in filter_fields
        )
        filter_query = (
            {filter_fields[0].name: filter_fields[0].json_sample}
            if filter_fields
            else {}
        )
        sort_fields = {
            "id",
            "created_at",
            "updated_at",
            *[item.name for item in filter_fields],
        }
        rendered_sort_fields = (
            "{" + ", ".join(repr(name) for name in sorted(sort_fields)) + "}"
        )
        schema_type_imports = []

        if uses_decimal:
            schema_type_imports.append("from decimal import Decimal")

        schema_typing_imports = []

        if uses_json:
            schema_typing_imports.append("Any")

        if uses_enum:
            schema_typing_imports.append("Literal")

        if schema_typing_imports:
            schema_type_imports.append(
                "from typing import "
                f"{', '.join(sorted(schema_typing_imports))}"
            )

        if uses_uuid:
            schema_type_imports.append("from uuid import UUID")

        context = {
            "module_name": singular_name,
            "table_name": table_name,
            "tag": table_name.replace("_", " ").title(),
            "class_name": class_name,
            "model_class": f"{class_name}Model",
            "entity_class": class_name,
            "repository_class": f"{class_name}Repository",
            "service_class": f"{class_name}Service",
            "create_class": f"{class_name}Create",
            "update_class": f"{class_name}Update",
            "response_class": f"{class_name}Response",
            "page_class": f"{class_name}Page",
            "model_preamble": "\n".join(preamble_parts),
            "all_model_columns": all_model_columns,
            "relationships": "\n".join(relationships),
            "entity_fields": entity_fields,
            "create_fields": create_fields,
            "update_fields": update_fields,
            "response_fields": response_fields,
            "lookup_fields": lookup_fields,
            "mapping_fields": mapping_fields,
            "assignment_fields": assignment_fields,
            "entity_datetime_imports": f"{date_prefix}datetime",
            "schema_datetime_imports": f"{date_prefix}datetime",
            "entity_extra_imports": type_imports,
            "schema_extra_imports": schema_type_imports,
            "router_extra_imports": router_type_imports,
            "router_datetime_imports": ", ".join(
                sorted(
                    {
                        item.py_type
                        for item in filter_fields
                        if item.py_type in {"date", "datetime"}
                    }
                )
            ),
            "filter_params": filter_params,
            "filter_assignments": filter_assignments,
            "filter_query_repr": repr(filter_query) if filter_query else "",
            "search_condition": search_condition,
            "repository_sqlalchemy_imports": (
                "func, or_, select" if search_condition else "func, select"
            ),
            "search_name": search_fields[0].name if search_fields else "",
            "search_sample_repr": (
                repr(search_fields[0].json_sample) if search_fields else ""
            ),
            "sort_fields": rendered_sort_fields,
            "create_payload": repr(sample_payload(base_fields)),
            "has_unique_fields": any(item.unique for item in crud_fields),
            "update_payload": repr(update_payload(base_fields)),
        }

        writer = Writer(force=force or update_mode, dry_run=dry_run)

        for template in MODULE_FILES:
            destination = module_dir / template.removesuffix(".j2")
            render_file(f"module/{template}", destination, writer, **context)

        writer.touch(module_dir / "__init__.py")

        apply_relationship_plan(
            root,
            relationship_plan,
            dry_run=dry_run,
        )

        if skip_test:
            typer.secho(
                "warning: required --belongs-to detected, test file not generated "
                "(create the related row first)",
                fg=typer.colors.YELLOW,
                err=True,
            )
        else:
            render_file(
                "module/test.py.j2",
                root / "tests" / f"test_{module_name}.py",
                writer,
                **context,
            )

        routes_path = root / "src" / "api" / "routes.py"

        if routes_path.is_file():
            routes_source = routes_path.read_text(encoding="utf-8")

            if "_MODULES_DIR" not in routes_source:
                typer.secho(
                    "warning: src/api/routes.py does not auto-discover routers; "
                    f"mount {module_name}.router manually",
                    fg=typer.colors.YELLOW,
                    err=True,
                )

        if migrate and not dry_run:
            if not (root / "alembic.ini").is_file():
                typer.secho(
                    "warning: alembic.ini not found, run 'modular make:db' first; "
                    "skipping migration",
                    fg=typer.colors.YELLOW,
                    err=True,
                )
            else:
                ensure_directory(root / "alembic" / "versions")
                python = project_python(root)
                run_in_project(
                    root,
                    [python, "-m", "alembic", "upgrade", "head"],
                )
                run_in_project(
                    root,
                    [
                        python,
                        "-m",
                        "alembic",
                        "revision",
                        "--autogenerate",
                        "-m",
                        f"{'update' if update_mode else 'add'} "
                        f"{module_name} module",
                    ],
                )
                run_in_project(
                    root,
                    [python, "-m", "alembic", "upgrade", "head"],
                )

        typer.secho(
            f"Module '{module_name}' "
            f"{'updated' if update_mode else 'generated'}.",
            fg=typer.colors.GREEN,
            bold=True,
        )
    except CliError as error:
        typer.secho(f"error: {error}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1) from error

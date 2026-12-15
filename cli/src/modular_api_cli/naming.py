from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from modular_api_cli.support import CliError

_MODULE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")
_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")
_TYPE_SPEC = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<args>[^)]*)\))?$")

RESERVED_FIELDS = {
    "id",
    "created_at",
    "updated_at",
    "metadata",
}


@dataclass(frozen=True)
class Field:
    name: str
    sql_type: str
    py_type: str
    optional: bool
    json_sample: Any
    length: int | None = None
    unique: bool = False
    index: bool = False
    default: str | None = None
    enum_values: tuple[str, ...] = ()

    @property
    def schema_type(self) -> str:
        if self.enum_values:
            values = ", ".join(repr(value) for value in self.enum_values)
            return f"Literal[{values}]"

        return self.py_type

    @property
    def filterable(self) -> bool:
        return self.py_type != "dict[str, Any]"


_FIELD_TYPES = {
    "str": ("String(255)", "str", "sample"),
    "text": ("Text", "str", "sample"),
    "int": ("Integer", "int", 1),
    "float": ("Float", "float", 1.5),
    "bool": ("Boolean", "bool", True),
    "date": ("Date", "date", "2026-01-01"),
    "datetime": ("DateTime(timezone=True)", "datetime", "2026-01-01T00:00:00"),
    "uuid": ("Uuid", "UUID", "00000000-0000-0000-0000-000000000000"),
    "decimal": ("Numeric(10, 2)", "Decimal", 1.5),
    "json": ("JSON", "dict[str, Any]", {"key": "value"}),
    "enum": ("String(50)", "str", "value"),
}

FIELD_TYPES = tuple(_FIELD_TYPES)


def validate_module_name(name: str) -> str:
    normalized = name.strip().lower().replace("-", "_").replace(" ", "_")

    if not _MODULE_NAME.match(normalized):
        raise CliError(
            "Module name must be snake_case and start with a letter "
            f"(got '{name}')"
        )

    return normalized


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "app"


def to_pascal(value: str) -> str:
    return "".join(part.capitalize() for part in value.split("_") if part)


def pluralize(value: str) -> str:
    if value.endswith("y") and len(value) > 1 and value[-2] not in "aeiou":
        return f"{value[:-1]}ies"
    if value.endswith(("s", "x", "z", "ch", "sh")):
        return f"{value}es"
    return f"{value}s"


def validate_field_name(name: str) -> str:
    if not _IDENTIFIER.match(name):
        raise CliError(f"Invalid field name '{name}'")

    if name in RESERVED_FIELDS:
        raise CliError(f"Field '{name}' is managed automatically")

    return name


def _default_literal(
    raw_type: str,
    value: str,
    enum_values: tuple[str, ...],
) -> str:
    if raw_type in {"str", "text"}:
        return repr(value)

    if raw_type == "enum":
        if value not in enum_values:
            choices = ", ".join(enum_values)
            raise CliError(
                f"Default '{value}' is not an enum choice ({choices})"
            )

        return repr(value)

    if raw_type == "int":
        try:
            return repr(int(value))
        except ValueError as error:
            raise CliError(f"Invalid int default '{value}'") from error

    if raw_type == "float":
        try:
            return repr(float(value))
        except ValueError as error:
            raise CliError(f"Invalid float default '{value}'") from error

    if raw_type == "decimal":
        try:
            return f"Decimal({value!r})"
        except Exception as error:
            raise CliError(f"Invalid decimal default '{value}'") from error

    if raw_type == "bool":
        normalized = value.strip().lower()

        if normalized in {"true", "1", "yes"}:
            return "True"

        if normalized in {"false", "0", "no"}:
            return "False"

        raise CliError(f"Invalid bool default '{value}'")

    raise CliError(f"Default is not supported for {raw_type} fields")


def build_field(
    name: str,
    raw_type: str,
    *,
    optional: bool = False,
    length: int | None = None,
    unique: bool = False,
    index: bool = False,
    default: str | None = None,
    enum_values: tuple[str, ...] = (),
) -> Field:
    raw_type = raw_type.strip().lower()

    if raw_type == "enum":
        choices = tuple(
            dict.fromkeys(value.strip() for value in enum_values if value.strip())
        )

        if not choices:
            raise CliError("Enum fields require choices, e.g. enum(draft|published)")

        enum_values = choices
        max_length = max(50, *(len(value) for value in choices))
        sql_type = f"String({max_length})"
        py_type = "str"
        sample = choices[0]
    else:
        spec = _FIELD_TYPES.get(raw_type)

        if spec is None:
            allowed = ", ".join(sorted(_FIELD_TYPES))
            raise CliError(f"Unknown type '{raw_type}' (allowed: {allowed})")

        sql_type, py_type, sample = spec

        if raw_type == "str":
            length = 255 if length is None else length
            sql_type = f"String({length})"
        elif length is not None:
            raise CliError(
                f"Length is only supported for str fields (got '{raw_type}')"
            )

    default_literal = (
        _default_literal(raw_type, default, enum_values)
        if default is not None
        else None
    )

    return Field(
        name=name,
        sql_type=sql_type,
        py_type=py_type,
        optional=optional,
        json_sample=sample,
        length=length,
        unique=unique,
        index=index,
        default=default_literal,
        enum_values=enum_values,
    )


def parse_fields(raw_fields: list[str]) -> list[Field]:
    fields: list[Field] = []
    seen: set[str] = set()

    for raw in raw_fields:
        if ":" not in raw:
            raise CliError(f"Invalid field '{raw}', expected name:type")

        name, rest = (part.strip() for part in raw.split(":", 1))
        segments = [segment.strip() for segment in rest.split(":")]
        type_spec = segments[0]
        options = [segment for segment in segments[1:] if segment]

        optional = type_spec.endswith("?")
        type_spec = type_spec.removesuffix("?").strip()

        name = validate_field_name(name)

        if name in seen:
            raise CliError(f"Duplicate field '{name}'")

        match = _TYPE_SPEC.match(type_spec)

        if match is None:
            allowed = ", ".join(sorted(_FIELD_TYPES))
            raise CliError(f"Unknown type '{type_spec}' (allowed: {allowed})")

        raw_type = match.group("type")
        args = match.group("args")
        length: int | None = None
        enum_values: tuple[str, ...] = ()

        if raw_type == "str":
            if args:
                try:
                    length = int(args)
                except ValueError as error:
                    raise CliError(
                        f"Invalid str length '{args}'"
                    ) from error
        elif raw_type == "enum":
            if not args:
                raise CliError(
                    "Enum fields require choices, e.g. enum(draft|published)"
                )

            enum_values = tuple(
                value.strip() for value in args.split("|") if value.strip()
            )
        elif args:
            raise CliError(
                f"Arguments are only supported for str and enum "
                f"(got '{raw_type}')"
            )

        unique = False
        index = False
        default: str | None = None

        for option in options:
            if option == "unique":
                unique = True
            elif option == "index":
                index = True
            elif option.startswith("default="):
                if default is not None:
                    raise CliError("Default can only be specified once")

                default = option.removeprefix("default=")
            else:
                raise CliError(
                    f"Unknown field option '{option}' "
                    "(allowed: unique, index, default=...)"
                )

        fields.append(
            build_field(
                name,
                raw_type,
                optional=optional,
                length=length,
                unique=unique,
                index=index,
                default=default,
                enum_values=enum_values,
            )
        )
        seen.add(name)

    return fields


def ordered_fields(fields: list[Field]) -> list[Field]:
    return [field for field in fields if not field.optional] + [
        field for field in fields if field.optional
    ]


def sample_payload(fields: list[Field]) -> dict[str, Any]:
    return {field.name: field.json_sample for field in fields}


def update_payload(fields: list[Field]) -> dict[str, Any]:
    if not fields:
        return {}

    field = fields[0]

    if field.enum_values:
        return {field.name: field.enum_values[-1]}

    samples: dict[str, Any] = {
        "str": "updated",
        "text": "updated",
        "int": 2,
        "float": 2.5,
        "bool": False,
        "date": "2027-01-01",
        "datetime": "2027-01-01T00:00:00",
        "UUID": "00000000-0000-0000-0000-000000000001",
        "Decimal": 2.5,
        "dict[str, Any]": {"updated": True},
    }

    return {field.name: samples[field.py_type]}


@dataclass(frozen=True)
class ModelInfo:
    module: str
    class_name: str
    table_name: str
    singular: str


@dataclass(frozen=True)
class BelongsTo:
    target: ModelInfo
    required: bool
    one_to_one: bool
    attribute: str | None = None

    @property
    def name(self) -> str:
        return self.attribute or self.target.singular

    @property
    def column(self) -> str:
        return f"{self.target.singular}_id"

    def as_field(self) -> Field:
        return Field(
            name=self.column,
            sql_type="",
            py_type="int",
            optional=not self.required,
            json_sample=1,
        )


@dataclass(frozen=True)
class Related:
    target: ModelInfo
    attribute: str

    @property
    def name(self) -> str:
        return self.attribute

    @property
    def module(self) -> str:
        return self.target.module

    @property
    def class_name(self) -> str:
        return self.target.class_name

    @property
    def table_name(self) -> str:
        return self.target.table_name

    @property
    def singular(self) -> str:
        return self.target.singular


def list_modules(root: Path) -> list[ModelInfo]:
    modules_dir = root / "src" / "modules"

    if not modules_dir.is_dir():
        return []

    modules: list[ModelInfo] = []

    for path in sorted(modules_dir.glob("*/model.py")):
        try:
            modules.append(inspect_module(root, path.parent.name))
        except (CliError, SyntaxError):
            continue

    return modules


def camel_to_snake(value: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", value).lower()


def inspect_module(root: Path, module: str) -> ModelInfo:
    path = root / "src" / "modules" / module / "model.py"

    if not path.is_file():
        raise CliError(
            f"Module '{module}' not found at {path}; create it first"
        )

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue

        table_name: str | None = None

        for statement in node.body:
            if not isinstance(statement, ast.Assign):
                continue

            for target in statement.targets:
                if isinstance(target, ast.Name) and target.id == "__tablename__":
                    table_name = ast.literal_eval(statement.value)

        if table_name:
            base_name = node.name.removesuffix("Model")
            return ModelInfo(
                module=module,
                class_name=node.name,
                table_name=table_name,
                singular=camel_to_snake(base_name),
            )

    raise CliError(f"No SQLAlchemy model with __tablename__ found in {path}")


def model_attribute_names(root: Path, module: str) -> set[str]:
    path = root / "src" / "modules" / module / "model.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names: set[str] = set()

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue

        for statement in node.body:
            if isinstance(statement, ast.AnnAssign):
                targets = [statement.target]
            elif isinstance(statement, ast.Assign):
                targets = statement.targets
            else:
                continue

            for target in targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)

    return names


def parse_belongs_to(raw: str) -> tuple[str, bool, bool]:
    target, _, mode = raw.partition(":")
    target = validate_module_name(target)
    required = mode in {"required", "required-one-to-one"}
    one_to_one = mode in {"one-to-one", "required-one-to-one"}

    if mode and mode not in {"required", "one-to-one", "required-one-to-one"}:
        raise CliError(
            f"Invalid relationship mode '{mode}' for --belongs-to "
            "(allowed: required, one-to-one, required-one-to-one)"
        )

    return target, required, one_to_one

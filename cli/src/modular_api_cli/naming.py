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


def singularize(value: str) -> str:
    if value.endswith("ies") and len(value) > 3:
        return f"{value[:-3]}y"
    if value.endswith("yses") and len(value) > 4:
        return f"{value[:-2]}is"
    if value.endswith(("sses", "uses", "xes", "zes", "ches", "shes")):
        return value[:-2]
    if value.endswith("s") and not value.endswith(("ss", "us", "is")):
        return value[:-1]
    return value


def pluralize(value: str) -> str:
    if value.endswith("ies") and len(value) > 3:
        return value
    if value.endswith("y") and len(value) > 1 and value[-2] not in "aeiou":
        return f"{value[:-1]}ies"
    if value.endswith(("s", "x", "z", "ch", "sh")):
        if value.endswith("s") and not value.endswith(("ss", "us", "is")):
            return value
        if value.endswith("is"):
            return f"{value[:-2]}es"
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
    bidirectional: bool = True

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
    bidirectional: bool = True
    association_table: str | None = None
    owns_association: bool = True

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


@dataclass(frozen=True)
class ModuleSnapshot:
    fields: list[Field]
    belongs_to: list[BelongsTo]
    has_one: list[Related]
    has_many: list[Related]
    many_to_many: list[Related]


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
                singular=singularize(camel_to_snake(base_name)),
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


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            return node.func.id
        if isinstance(node.func, ast.Attribute):
            return node.func.attr
    return None


def _keyword_value(call: ast.Call, name: str) -> ast.AST | None:
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _bool_keyword(call: ast.Call, name: str) -> bool:
    value = _keyword_value(call, name)
    return isinstance(value, ast.Constant) and value.value is True


def _annotation_optional(annotation: ast.AST) -> bool:
    text = ast.unparse(annotation)
    return re.search(r"\bNone\b", text) is not None


def _sql_type_from_node(node: ast.AST) -> tuple[str, int | None] | None:
    if isinstance(node, ast.Name):
        mapping = {
            "Text": "text",
            "Integer": "int",
            "Float": "float",
            "Boolean": "bool",
            "Date": "date",
            "Uuid": "uuid",
            "JSON": "json",
        }
        return (mapping[node.id], None) if node.id in mapping else None

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        name = node.func.id

        if name == "String":
            length = 255
            if node.args and isinstance(node.args[0], ast.Constant):
                length = int(node.args[0].value)
            return "str", length

        if name == "DateTime":
            return "datetime", None

        if name == "Numeric":
            return "decimal", None

    return None


def _foreign_key_table(node: ast.AST) -> str | None:
    for child in ast.walk(node):
        if (
            isinstance(child, ast.Call)
            and isinstance(child.func, ast.Name)
            and child.func.id == "ForeignKey"
            and child.args
            and isinstance(child.args[0], ast.Constant)
            and isinstance(child.args[0].value, str)
        ):
            return child.args[0].value.split(".", 1)[0]
    return None


def _default_value(node: ast.AST, raw_type: str) -> str | None:
    if raw_type == "decimal":
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "Decimal"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ):
            return str(node.args[0].value)
        return None

    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None

    if raw_type in {"str", "text", "enum"}:
        return str(value)
    if raw_type == "bool":
        return "true" if value else "false"
    if raw_type in {"int", "float"}:
        return str(value)
    return None


def _enum_values_by_field(
    root: Path,
    module: str,
    class_name: str,
) -> dict[str, tuple[str, ...]]:
    path = root / "src" / "modules" / module / "schema.py"
    if not path.is_file():
        return {}

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    target = f"{class_name}Create"
    result: dict[str, tuple[str, ...]] = {}

    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name != target:
            continue

        for statement in node.body:
            if not isinstance(statement, ast.AnnAssign):
                continue
            if not isinstance(statement.target, ast.Name):
                continue

            annotation = statement.annotation
            if not (
                isinstance(annotation, ast.Subscript)
                and isinstance(annotation.value, ast.Name)
                and annotation.value.id == "Literal"
            ):
                continue

            slice_node = annotation.slice
            elements = (
                slice_node.elts
                if isinstance(slice_node, ast.Tuple)
                else [slice_node]
            )
            values: list[str] = []

            for element in elements:
                try:
                    values.append(str(ast.literal_eval(element)))
                except (ValueError, SyntaxError):
                    pass

            if values:
                result[statement.target.id] = tuple(values)

    return result


def inspect_module_snapshot(root: Path, module: str) -> ModuleSnapshot:
    info = inspect_module(root, module)
    path = root / "src" / "modules" / module / "model.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules = list_modules(root)
    by_table = {item.table_name: item for item in modules}
    by_class = {item.class_name: item for item in modules}
    enums = _enum_values_by_field(root, module, to_pascal(info.singular))

    fields: list[Field] = []
    fk_infos: dict[str, tuple[str, ModelInfo, bool, bool]] = {}
    relationship_nodes: list[tuple[str, ast.AnnAssign]] = []

    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue

        table_name: str | None = None
        for statement in node.body:
            if isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if isinstance(target, ast.Name) and target.id == "__tablename__":
                        table_name = ast.literal_eval(statement.value)

        if table_name != info.table_name:
            continue

        for statement in node.body:
            if not isinstance(statement, ast.AnnAssign):
                continue
            if not isinstance(statement.target, ast.Name):
                continue

            name = statement.target.id
            if name in RESERVED_FIELDS:
                continue

            value = statement.value
            if not isinstance(value, ast.Call):
                continue

            call_name = _call_name(value)

            if call_name == "relationship":
                relationship_nodes.append((name, statement))
                continue

            if call_name != "mapped_column":
                continue

            fk_table = _foreign_key_table(value)

            if fk_table is not None:
                target = by_table.get(fk_table)
                if target is None:
                    table_singular = singularize(fk_table)
                    target = ModelInfo(
                        module=fk_table,
                        class_name=f"{to_pascal(table_singular)}Model",
                        table_name=fk_table,
                        singular=table_singular,
                    )
                optional = _annotation_optional(statement.annotation)
                nullable_node = _keyword_value(value, "nullable")
                if isinstance(nullable_node, ast.Constant):
                    optional = bool(nullable_node.value)
                unique = _bool_keyword(value, "unique")
                fk_infos[target.module] = (
                    name,
                    target,
                    not optional,
                    unique,
                )
                continue

            type_node = value.args[0] if value.args else None
            parsed_type = (
                _sql_type_from_node(type_node)
                if type_node is not None
                else None
            )
            if parsed_type is None:
                raise CliError(
                    f"Cannot inspect column '{name}' in module '{module}'"
                )

            raw_type, length = parsed_type
            enum_values = enums.get(name, ())

            if enum_values:
                raw_type = "enum"
                length = None

            optional = _annotation_optional(statement.annotation)
            nullable_node = _keyword_value(value, "nullable")
            if isinstance(nullable_node, ast.Constant):
                optional = bool(nullable_node.value)

            default_node = _keyword_value(value, "default")
            default = (
                _default_value(default_node, raw_type)
                if default_node is not None
                else None
            )

            fields.append(
                build_field(
                    name,
                    raw_type,
                    optional=optional,
                    length=length,
                    unique=_bool_keyword(value, "unique"),
                    index=_bool_keyword(value, "index"),
                    default=default,
                    enum_values=enum_values,
                )
            )

    belongs_to: list[BelongsTo] = []
    has_one: list[Related] = []
    has_many: list[Related] = []
    many_to_many: list[Related] = []
    consumed_fk: set[str] = set()

    for attribute, statement in relationship_nodes:
        annotation_text = ast.unparse(statement.annotation)
        class_matches = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*?Model)\b", annotation_text)
        target = next(
            (by_class[name] for name in class_matches if name in by_class),
            None,
        )
        if target is None:
            continue

        value = statement.value
        assert isinstance(value, ast.Call)
        secondary_node = _keyword_value(value, "secondary")
        is_list = re.search(r"\blist\s*\[", annotation_text) is not None
        bidirectional = any(
            keyword.arg in {"back_populates", "backref"}
            for keyword in value.keywords
        )

        if secondary_node is not None:
            association_table: str | None = None
            owns_association = True
            if isinstance(secondary_node, ast.Constant) and isinstance(
                secondary_node.value, str
            ):
                association_table = secondary_node.value
                owns_association = False
            elif isinstance(secondary_node, ast.Name):
                association_table = secondary_node.id
            many_to_many.append(
                Related(
                    target=target,
                    attribute=attribute,
                    bidirectional=bidirectional,
                    association_table=association_table,
                    owns_association=owns_association,
                )
            )
            continue

        if not is_list and target.module in fk_infos:
            _column_name, fk_target, required, one_to_one = fk_infos.pop(
                target.module
            )
            consumed_fk.add(target.module)
            belongs_to.append(
                BelongsTo(
                    target=fk_target,
                    required=required,
                    one_to_one=one_to_one,
                    attribute=attribute,
                    bidirectional=bidirectional,
                )
            )
            continue

        if is_list:
            has_many.append(
                Related(
                    target=target,
                    attribute=attribute,
                    bidirectional=bidirectional,
                )
            )
        else:
            has_one.append(
                Related(
                    target=target,
                    attribute=attribute,
                    bidirectional=bidirectional,
                )
            )

    for fk_target, (_column, target, required, one_to_one) in fk_infos.items():
        if fk_target in consumed_fk:
            continue
        belongs_to.append(
            BelongsTo(
                target=target,
                required=required,
                one_to_one=one_to_one,
            )
        )

    return ModuleSnapshot(
        fields=fields,
        belongs_to=belongs_to,
        has_one=has_one,
        has_many=has_many,
        many_to_many=many_to_many,
    )

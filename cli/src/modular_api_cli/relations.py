from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

from modular_api_cli.naming import (
    BelongsTo,
    ModelInfo,
    Related,
    inspect_module,
    to_pascal,
)
from modular_api_cli.support import CliError


@dataclass
class RelationshipPlan:
    belongs_to_back: dict[str, str] = field(default_factory=dict)
    has_one_back: dict[str, str] = field(default_factory=dict)
    has_many_back: dict[str, str] = field(default_factory=dict)
    many_to_many_back: dict[str, str] = field(default_factory=dict)
    model_updates: list["ModelInverseUpdate"] = field(default_factory=list)
    api_exposures: list["ApiRelationExposure"] = field(default_factory=list)


@dataclass
class ModelInverseUpdate:
    target: ModelInfo
    attr: str
    collection: bool
    kind: str
    current_attr: str
    current_module: str
    current_singular: str
    current_table_name: str
    current_model_class: str
    existing: bool
    association_table: str | None = None


@dataclass
class ApiRelationExposure:
    owner_module: str
    child_module: str
    attr: str
    collection: bool


@dataclass
class _RelationshipNode:
    attr: str
    statement: ast.AnnAssign
    call: ast.Call
    target_classes: set[str]


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            return node.func.id
        if isinstance(node.func, ast.Attribute):
            return node.func.attr
    return None


def _line_start_offsets(source: str) -> list[int]:
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    return offsets


def _node_offsets(source: str, node: ast.AST) -> tuple[int, int]:
    offsets = _line_start_offsets(source)
    start = offsets[node.lineno - 1] + node.col_offset
    end = offsets[node.end_lineno - 1] + node.end_col_offset
    return start, end


def _apply_edits(source: str, edits: list[tuple[int, int, str]]) -> str:
    for start, end, replacement in sorted(edits, key=lambda item: item[0], reverse=True):
        source = source[:start] + replacement + source[end:]
    return source


def _parse_model(path: Path) -> tuple[str, ast.Module]:
    source = path.read_text(encoding="utf-8")
    return source, ast.parse(source, filename=str(path))


def _model_class_node(tree: ast.Module, class_name: str) -> ast.ClassDef | None:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return node
    return None


def _class_attribute_names(class_node: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for statement in class_node.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            names.add(statement.target.id)
        elif isinstance(statement, ast.Assign):
            for target in statement.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(statement.name)
    return names


def _relationship_nodes(class_node: ast.ClassDef) -> list[_RelationshipNode]:
    nodes: list[_RelationshipNode] = []
    for statement in class_node.body:
        if not isinstance(statement, ast.AnnAssign):
            continue
        if not isinstance(statement.target, ast.Name):
            continue
        if not isinstance(statement.value, ast.Call):
            continue
        if _call_name(statement.value) != "relationship":
            continue

        annotation = ast.unparse(statement.annotation)
        matches = set(
            re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*?Model)\b", annotation)
        )
        nodes.append(
            _RelationshipNode(
                attr=statement.target.id,
                statement=statement,
                call=statement.value,
                target_classes=matches,
            )
        )
    return nodes


def _find_relationship_to(
    class_node: ast.ClassDef,
    target_class: str,
) -> _RelationshipNode | None:
    matches = [
        node for node in _relationship_nodes(class_node)
        if target_class in node.target_classes
    ]
    if not matches:
        return None
    if len(matches) > 1:
        # Prefer a relationship without secondary (direct FK relation).
        for node in matches:
            if not any(keyword.arg == "secondary" for keyword in node.call.keywords):
                return node
    return matches[0]


def _keyword(call: ast.Call, name: str) -> ast.keyword | None:
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword
    return None


def _column_optional(
    source: str,
    class_node: ast.ClassDef,
    column: str,
) -> bool:
    for statement in class_node.body:
        if not isinstance(statement, ast.AnnAssign):
            continue
        if not isinstance(statement.target, ast.Name):
            continue
        if statement.target.id != column:
            continue

        annotation = ast.unparse(statement.annotation)
        optional = re.search(r"\bNone\b", annotation) is not None
        if isinstance(statement.value, ast.Call):
            nullable = _keyword(statement.value, "nullable")
            if nullable is not None and isinstance(nullable.value, ast.Constant):
                optional = bool(nullable.value.value)
        return optional

    return True


def _relationship_expression(
    *,
    back_populates: str,
    collection: bool,
    singular_uselist: bool = False,
    association_table: str | None = None,
    preserve_call: ast.Call | None = None,
) -> str:
    arguments: list[str] = []

    if preserve_call is not None:
        arguments.extend(ast.unparse(arg) for arg in preserve_call.args)
        for keyword in preserve_call.keywords:
            if keyword.arg in {"back_populates", "backref"}:
                continue
            if keyword.arg == "secondary" and association_table is not None:
                continue
            if keyword.arg == "uselist" and singular_uselist:
                continue
            arguments.append(f"{keyword.arg}={ast.unparse(keyword.value)}")

    if association_table is not None:
        arguments = [arg for arg in arguments if not arg.startswith("secondary=")]
        arguments.append(f'secondary="{association_table}"')

    if singular_uselist:
        arguments.append("uselist=False")

    arguments.append(f'back_populates="{back_populates}"')

    return f"relationship({', '.join(arguments)})"


def _type_checking_import_line(module: str, class_name: str) -> str:
    return f"from src.modules.{module}.model import {class_name}"


def _add_type_checking_import(
    source: str,
    tree: ast.Module,
    module: str,
    class_name: str,
) -> tuple[str, list[tuple[int, int, str]]]:
    import_module = f"src.modules.{module}.model"
    import_line = _type_checking_import_line(module, class_name)

    for node in tree.body:
        if not (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id == "TYPE_CHECKING"
        ):
            continue

        for child in ast.walk(node):
            if (
                isinstance(child, ast.ImportFrom)
                and child.module == import_module
                and any(alias.name == class_name for alias in child.names)
            ):
                return source, []

        last_statement = node.body[-1]
        offsets = _line_start_offsets(source)
        insert_at = offsets[last_statement.end_lineno]
        return source, [(insert_at, insert_at, f"    {import_line}\n")]

    has_tc_import = False
    last_import_line = 0
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "typing":
            if any(alias.name == "TYPE_CHECKING" for alias in node.names):
                has_tc_import = True
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            last_import_line = max(last_import_line, node.end_lineno)

    offsets = _line_start_offsets(source)
    insert_at = offsets[last_import_line] if last_import_line else 0
    prefix = ""
    if insert_at and not source[:insert_at].endswith("\n"):
        prefix = "\n"
    lines = []
    if not has_tc_import:
        lines.append("from typing import TYPE_CHECKING")
        lines.append("")
    lines.extend(
        [
            "if TYPE_CHECKING:",
            f"    {import_line}",
            "",
        ]
    )
    insertion = prefix + "\n".join(lines) + "\n"
    return source, [(insert_at, insert_at, insertion)]


def _patch_model_update(
    root: Path,
    update: ModelInverseUpdate,
) -> None:
    path = root / "src" / "modules" / update.target.module / "model.py"
    source, tree = _parse_model(path)
    class_node = _model_class_node(tree, update.target.class_name)
    if class_node is None:
        raise CliError(
            f"Model class '{update.target.class_name}' not found in {path}"
        )

    relationship_node = None
    if update.existing:
        for node in _relationship_nodes(class_node):
            if node.attr == update.attr:
                relationship_node = node
                break
    if relationship_node is None:
        relationship_node = _find_relationship_to(
            class_node, update.current_model_class
        )

    class_attrs = _class_attribute_names(class_node)
    if relationship_node is None and update.attr in class_attrs:
        raise CliError(
            f"Cannot add relation to '{update.target.module}': "
            f"attribute '{update.attr}' already exists in "
            f"{update.target.class_name}"
        )

    source, edits = _add_type_checking_import(
        source,
        tree,
        update.current_module,
        update.current_model_class,
    )

    relationship_import = None
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "sqlalchemy.orm":
            relationship_import = node
            names = [alias.name for alias in node.names]
            if "relationship" not in names:
                names.append("relationship")
                start, end = _node_offsets(source, node)
                edits.append(
                    (
                        start,
                        end,
                        f"from sqlalchemy.orm import {', '.join(names)}",
                    )
                )
            break

    if relationship_import is None:
        last_import_line = 0
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                last_import_line = max(last_import_line, node.end_lineno)
        offsets = _line_start_offsets(source)
        insert_at = offsets[last_import_line] if last_import_line else 0
        prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
        edits.append(
            (insert_at, insert_at, f"{prefix}from sqlalchemy.orm import relationship\n")
        )

    if relationship_node is not None:
        expression = _relationship_expression(
            back_populates=update.current_attr,
            collection=update.collection,
            singular_uselist=(
                update.kind in {"belongs-to", "one-to-one", "has-one"}
                and not update.collection
            ),
            association_table=update.association_table,
            preserve_call=relationship_node.call,
        )
        start, end = _node_offsets(source, relationship_node.call)
        edits.append((start, end, expression))
    else:
        if update.kind == "many-to-many":
            annotation = f'Mapped[list["{update.current_model_class}"]]'
        elif update.collection:
            annotation = f'Mapped[list["{update.current_model_class}"]]'
        elif update.kind in {"belongs-to", "one-to-one"}:
            annotation = f'Mapped["{update.current_model_class} | None"]'
        else:
            nullable = _column_optional(
                source,
                class_node,
                f"{update.current_singular}_id",
            )
            annotation = (
                f'Mapped["{update.current_model_class} | None"]'
                if nullable
                else f'Mapped["{update.current_model_class}"]'
            )

        expression = _relationship_expression(
            back_populates=update.current_attr,
            collection=update.collection,
            singular_uselist=(
                update.kind in {"belongs-to", "one-to-one", "has-one"}
                and not update.collection
            ),
            association_table=update.association_table,
        )
        offsets = _line_start_offsets(source)
        insert_at = offsets[class_node.end_lineno]
        prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
        insertion = (
            f"{prefix}    {update.attr}: {annotation} = {expression}\n"
        )
        edits.append((insert_at, insert_at, insertion))

    updated = _apply_edits(source, edits)
    path.write_text(updated, encoding="utf-8")


def plan_relationships(
    root: Path,
    module_name: str,
    singular_name: str,
    class_name: str,
    table_name: str,
    belongs_to: list[BelongsTo],
    has_one: list[Related],
    has_many: list[Related],
    many_to_many: list[Related],
) -> RelationshipPlan:
    plan = RelationshipPlan()
    current_model_class = f"{class_name}Model"

    def relation_state(target: ModelInfo, target_class: str):
        target_path = root / "src" / "modules" / target.module / "model.py"
        source, tree = _parse_model(target_path)
        target_node = _model_class_node(tree, target.class_name)
        if target_node is None:
            raise CliError(
                f"Model class '{target.class_name}' not found in {target_path}"
            )
        existing = _find_relationship_to(target_node, target_class)
        return source, target_node, existing

    for relation in belongs_to:
        if not relation.bidirectional:
            continue
        target = relation.target
        _source, target_node, existing = relation_state(
            target, current_model_class
        )
        candidate = singular_name if relation.one_to_one else table_name
        if existing is None and candidate in _class_attribute_names(target_node):
            raise CliError(
                f"Cannot add relation to '{target.module}': attribute "
                f"'{candidate}' already exists in {target.class_name}"
            )
        attr = existing.attr if existing is not None else candidate
        using_existing = existing is not None and existing.attr == attr
        plan.belongs_to_back[target.module] = attr
        plan.model_updates.append(
            ModelInverseUpdate(
                target=target,
                attr=attr,
                collection=not relation.one_to_one,
                kind="belongs-to" if not relation.one_to_one else "one-to-one",
                current_attr=relation.name,
                current_module=module_name,
                current_singular=singular_name,
                current_table_name=table_name,
                current_model_class=current_model_class,
                existing=using_existing,
            )
        )
        plan.api_exposures.append(
            ApiRelationExposure(
                owner_module=target.module,
                child_module=module_name,
                attr=attr,
                collection=not relation.one_to_one,
            )
        )

    for kind, relations, back_map in (
        ("has-one", has_one, plan.has_one_back),
        ("has-many", has_many, plan.has_many_back),
    ):
        for relation in relations:
            if not relation.bidirectional:
                continue
            target = relation.target
            _source, target_node, existing = relation_state(
                target, current_model_class
            )
            candidate = singular_name
            if existing is None and candidate in _class_attribute_names(target_node):
                raise CliError(
                    f"Cannot add relation to '{target.module}': attribute "
                    f"'{candidate}' already exists in {target.class_name}"
                )
            attr = existing.attr if existing is not None else candidate
            using_existing = existing is not None and existing.attr == attr
            back_map[target.module] = attr
            plan.model_updates.append(
                ModelInverseUpdate(
                    target=target,
                    attr=attr,
                    collection=False,
                    kind=kind,
                    current_attr=relation.name,
                    current_module=module_name,
                    current_singular=singular_name,
                    current_table_name=table_name,
                    current_model_class=current_model_class,
                    existing=using_existing,
                )
            )
            plan.api_exposures.append(
                ApiRelationExposure(
                    owner_module=module_name,
                    child_module=target.module,
                    attr=relation.name,
                    collection=kind == "has-many",
                )
            )

    for relation in many_to_many:
        if not relation.bidirectional:
            continue
        target = relation.target
        _source, target_node, existing = relation_state(
            target, current_model_class
        )
        candidate = table_name
        if existing is None and candidate in _class_attribute_names(target_node):
            raise CliError(
                f"Cannot add relation to '{target.module}': attribute "
                f"'{candidate}' already exists in {target.class_name}"
            )
        attr = existing.attr if existing is not None else candidate
        using_existing = existing is not None and existing.attr == attr
        association = "_".join(sorted((table_name, target.table_name)))
        plan.many_to_many_back[target.module] = attr
        plan.model_updates.append(
            ModelInverseUpdate(
                target=target,
                attr=attr,
                collection=True,
                kind="many-to-many",
                current_attr=relation.name,
                current_module=module_name,
                current_singular=singular_name,
                current_table_name=table_name,
                current_model_class=current_model_class,
                existing=using_existing,
                association_table=association,
            )
        )
        if relation.owns_association:
            plan.api_exposures.append(
                ApiRelationExposure(
                    owner_module=target.module,
                    child_module=module_name,
                    attr=attr,
                    collection=True,
                )
            )
        else:
            plan.api_exposures.append(
                ApiRelationExposure(
                    owner_module=module_name,
                    child_module=target.module,
                    attr=relation.name,
                    collection=True,
                )
            )

    return plan


def apply_relationship_plan(
    root: Path,
    plan: RelationshipPlan,
    *,
    dry_run: bool,
) -> None:
    if dry_run:
        return

    for update in plan.model_updates:
        _patch_model_update(root, update)

    for exposure in plan.api_exposures:
        patch_api_relation(root, exposure)


def _response_class_name(root: Path, module: str, info: ModelInfo) -> str | None:
    path = root / "src" / "modules" / module / "schema.py"
    if not path.is_file():
        return None
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = [
        node.name for node in tree.body if isinstance(node, ast.ClassDef)
    ]
    preferred = f"{to_pascal(info.singular)}Response"
    if preferred in names:
        return preferred
    for name in names:
        if name.endswith("Response"):
            return name
    return None


def _patch_schema(
    root: Path,
    exposure: ApiRelationExposure,
) -> None:
    owner_info = inspect_module(root, exposure.owner_module)
    child_info = inspect_module(root, exposure.child_module)
    owner_path = root / "src" / "modules" / exposure.owner_module / "schema.py"
    child_response = _response_class_name(root, exposure.child_module, child_info)
    owner_response = _response_class_name(root, exposure.owner_module, owner_info)

    if owner_response is None or child_response is None:
        raise CliError(
            "Cannot expose relation in schema: response class not found for "
            f"'{exposure.owner_module}' or '{exposure.child_module}'"
        )

    source = owner_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(owner_path))
    if re.search(rf"\b{re.escape(exposure.attr)}\s*:", source) and any(
        isinstance(node, ast.ClassDef)
        and node.name == owner_response
        and any(
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.target.id == exposure.attr
            for statement in node.body
        )
        for node in tree.body
    ):
        return

    response_node = next(
        (
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == owner_response
        ),
        None,
    )
    if response_node is None:
        raise CliError(f"Response class '{owner_response}' not found")

    edits: list[tuple[int, int, str]] = []
    import_line = (
        f"from src.modules.{exposure.child_module}.schema import {child_response}"
    )
    if import_line not in source:
        last_import_line = 0
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                last_import_line = max(last_import_line, node.end_lineno)
        offsets = _line_start_offsets(source)
        insert_at = offsets[last_import_line] if last_import_line else 0
        prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
        edits.append((insert_at, insert_at, f"{prefix}{import_line}\n"))

    offsets = _line_start_offsets(source)
    if exposure.collection:
        field_line = f"    {exposure.attr}: list[{child_response}] = []\n"
    else:
        field_line = f"    {exposure.attr}: {child_response} | None = None\n"
    insert_at = offsets[response_node.end_lineno]
    prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
    edits.append((insert_at, insert_at, f"{prefix}{field_line}"))
    owner_path.write_text(_apply_edits(source, edits), encoding="utf-8")


def _patch_entity(
    root: Path,
    exposure: ApiRelationExposure,
) -> None:
    owner_info = inspect_module(root, exposure.owner_module)
    entity_path = root / "src" / "modules" / exposure.owner_module / "entity.py"
    source = entity_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(entity_path))
    entity_class = to_pascal(owner_info.singular)
    entity_node = next(
        (
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == entity_class
        ),
        None,
    )
    if entity_node is None:
        raise CliError(f"Entity class '{entity_class}' not found in {entity_path}")
    if any(
        isinstance(statement, ast.AnnAssign)
        and isinstance(statement.target, ast.Name)
        and statement.target.id == exposure.attr
        for statement in entity_node.body
    ):
        return

    edits: list[tuple[int, int, str]] = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module == "dataclasses":
            names = [alias.name for alias in node.names]
            if "field" not in names:
                names.append("field")
                start, end = _node_offsets(source, node)
                edits.append(
                    (
                        start,
                        end,
                        f"from dataclasses import {', '.join(names)}",
                    )
                )
            break

    if exposure.collection:
        field_line = (
            f"    {exposure.attr}: list = field(default_factory=list)\n"
        )
    else:
        field_line = f"    {exposure.attr}: object | None = None\n"

    offsets = _line_start_offsets(source)
    insert_at = offsets[entity_node.end_lineno]
    prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
    edits.append((insert_at, insert_at, f"{prefix}{field_line}"))
    entity_path.write_text(_apply_edits(source, edits), encoding="utf-8")


_HELPER_SOURCE = '''\
def _loaded_relation(model, name, default):
    if name in sa_inspect(model).unloaded:
        return default
    value = getattr(model, name)
    if isinstance(default, list):
        return list(value) if value is not None else []
    return value
'''


def _patch_repository(
    root: Path,
    exposure: ApiRelationExposure,
) -> None:
    owner_info = inspect_module(root, exposure.owner_module)
    repo_path = root / "src" / "modules" / exposure.owner_module / "repository.py"
    source = repo_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(repo_path))
    model_class = owner_info.class_name
    load_expr = f"selectinload({model_class}.{exposure.attr})"

    if "_loaded_relation" not in source:
        last_import_line = 0
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                last_import_line = max(last_import_line, node.end_lineno)
        offsets = _line_start_offsets(source)
        insert_at = offsets[last_import_line] if last_import_line else 0
        prefix = "" if insert_at == 0 or source[:insert_at].endswith("\n") else "\n"
        imports = []
        if "from sqlalchemy import inspect as sa_inspect" not in source:
            imports.append("from sqlalchemy import inspect as sa_inspect")
        if "from sqlalchemy.orm import selectinload" not in source:
            imports.append("from sqlalchemy.orm import selectinload")
        block = "\n".join(
            [
                *imports,
                "",
                _HELPER_SOURCE.rstrip(),
                "",
                "",
            ]
        )
        source = (
            source[:insert_at]
            + prefix
            + block
            + source[insert_at:]
        )
        tree = ast.parse(source, filename=str(repo_path))

    edits: list[tuple[int, int, str]] = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        if node.name == "_to_entity":
            for child in ast.walk(node):
                if not isinstance(child, ast.Return) or child.value is None:
                    continue
                if not isinstance(child.value, ast.Call):
                    continue
                call = child.value
                if any(keyword.arg == exposure.attr for keyword in call.keywords):
                    continue
                default = "[]" if exposure.collection else "None"
                argument = (
                    f'{exposure.attr}=_loaded_relation('
                    f'model, "{exposure.attr}", {default})'
                )
                if call.end_lineno == call.lineno:
                    start, end = _node_offsets(source, call)
                    segment = source[start:end]
                    close = segment.rfind(")")
                    insert_at = start + close
                    comma = "" if segment[close - 1 : close] in {"(", " "} else ", "
                    edits.append(
                        (insert_at, insert_at, f"{comma}{argument}")
                    )
                else:
                    offsets = _line_start_offsets(source)
                    insert_at = offsets[call.end_lineno - 1]
                    call_line_start = offsets[call.lineno - 1]
                    call_line_end = source.find("\n", call_line_start)
                    if call_line_end == -1:
                        call_line_end = len(source)
                    call_line = source[call_line_start:call_line_end]
                    base_indent = len(call_line) - len(call_line.lstrip(" "))
                    indent = " " * (base_indent + 4)
                    edits.append(
                        (insert_at, insert_at, f"{indent}{argument},\n")
                    )

    loaded_select_ids: set[int] = set()
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "options"
        ):
            continue
        contains_load = any(
            load_expr in ast.unparse(argument) for argument in node.args
        )
        base = node.func.value
        while (
            isinstance(base, ast.Call)
            and isinstance(base.func, ast.Attribute)
            and base.func.attr == "options"
        ):
            if any(
                load_expr in ast.unparse(argument)
                for argument in base.args
            ):
                contains_load = True
            base = base.func.value
        if (
            contains_load
            and isinstance(base, ast.Call)
            and isinstance(base.func, ast.Name)
            and base.func.id == "select"
            and base.args
            and isinstance(base.args[0], ast.Name)
            and base.args[0].id == model_class
        ):
            loaded_select_ids.add(id(base))

    seen_call_offsets: set[tuple[int, int]] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        is_get = (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
            and isinstance(node.func.value, ast.Attribute)
            and node.func.value.attr == "session"
        )
        is_select = (
            isinstance(node.func, ast.Name)
            and node.func.id == "select"
            and len(node.args) >= 1
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == model_class
        )
        if not (is_get or is_select):
            continue

        if is_get:
            if len(node.args) < 2 or not (
                isinstance(node.args[0], ast.Name)
                and node.args[0].id == model_class
            ):
                continue

        node_key = _node_offsets(source, node)
        if node_key in seen_call_offsets:
            continue
        seen_call_offsets.add(node_key)
        start, end = node_key

        if is_select:
            if id(node) in loaded_select_ids:
                continue
            segment = source[start:end]
            if load_expr in segment:
                continue
            edits.append((end, end, f".options({load_expr})"))
            continue

        options_keyword = _keyword(node, "options")
        if options_keyword is None:
            edits.append((end - 1, end - 1, f", options=[{load_expr}]"))
            continue

        if load_expr in source[_node_offsets(source, options_keyword.value)[0] : _node_offsets(source, options_keyword.value)[1]]:
            continue
        value_start, value_end = _node_offsets(source, options_keyword.value)
        value_segment = source[value_start:value_end]
        if isinstance(options_keyword.value, (ast.List, ast.Tuple)):
            close = value_segment.rfind("]") if isinstance(options_keyword.value, ast.List) else value_segment.rfind(")")
            insert_at = value_start + close
            separator = "" if value_segment[close - 1 : close] in {"[", "(", " "} else ", "
            edits.append((insert_at, insert_at, f"{separator}{load_expr}"))
        else:
            edits.append(
                (
                    value_start,
                    value_end,
                    f"[{load_expr}, {value_segment}]",
                )
            )

    repo_path.write_text(_apply_edits(source, edits), encoding="utf-8")


def patch_api_relation(root: Path, exposure: ApiRelationExposure) -> None:
    _patch_schema(root, exposure)
    _patch_entity(root, exposure)
    _patch_repository(root, exposure)

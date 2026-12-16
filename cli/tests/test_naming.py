import pytest

from modular_api_cli.naming import (
    parse_fields,
    pluralize,
    singularize,
    to_pascal,
    validate_module_name,
)
from modular_api_cli.support import CliError


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("category", "categories"),
        ("post", "posts"),
        ("box", "boxes"),
        ("dish", "dishes"),
        ("day", "days"),
        ("posts", "posts"),
        ("categories", "categories"),
        ("status", "statuses"),
        ("analysis", "analyses"),
    ],
)
def test_pluralize(value, expected):
    assert pluralize(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("post", "post"),
        ("posts", "post"),
        ("category", "category"),
        ("categories", "category"),
        ("status", "status"),
        ("statuses", "status"),
        ("analysis", "analysis"),
        ("analyses", "analysis"),
        ("users", "user"),
    ],
)
def test_singularize(value, expected):
    assert singularize(value) == expected


def test_to_pascal():
    assert to_pascal("blog_post") == "BlogPost"


def test_validate_module_name():
    assert validate_module_name("Blog-Post") == "blog_post"

    with pytest.raises(CliError):
        validate_module_name("3posts")


def test_parse_fields():
    fields = parse_fields(["title:str", "body:text?", "published:bool"])

    assert [field.name for field in fields] == ["title", "body", "published"]
    assert fields[1].optional is True
    assert fields[2].py_type == "bool"


def test_parse_fields_with_length():
    field = parse_fields(["title:str(120)?"])[0]

    assert field.sql_type == "String(120)"
    assert field.length == 120
    assert field.optional is True


def test_parse_fields_rejects_unknown_type():
    with pytest.raises(CliError):
        parse_fields(["title:bogus"])


def test_parse_fields_with_constraints():
    field = parse_fields(["email:str(255):unique:index"])[0]

    assert field.unique is True
    assert field.index is True
    assert field.sql_type == "String(255)"


def test_parse_fields_with_enum_default():
    field = parse_fields(
        ["status:enum(draft|published):default=draft"]
    )[0]

    assert field.enum_values == ("draft", "published")
    assert field.schema_type == "Literal['draft', 'published']"
    assert field.default == "'draft'"


def test_parse_fields_with_uuid_decimal_json():
    uuid_field, decimal_field, json_field = parse_fields(
        ["external_id:uuid", "price:decimal", "meta:json?"]
    )

    assert uuid_field.py_type == "UUID"
    assert decimal_field.sql_type == "Numeric(10, 2)"
    assert json_field.py_type == "dict[str, Any]"
    assert json_field.optional is True


def test_parse_fields_with_supported_defaults():
    fields = parse_fields(
        [
            "name:str:default=guest",
            "count:int:default=3",
            "rating:float:default=2.5",
            "price:decimal:default=19.99",
            "active:bool:default=no",
        ]
    )

    assert [field.default for field in fields] == [
        "'guest'",
        "3",
        "2.5",
        "Decimal('19.99')",
        "False",
    ]


def test_parse_fields_rejects_unsupported_defaults():
    with pytest.raises(CliError):
        parse_fields(["external_id:uuid:default=..."])
    with pytest.raises(CliError):
        parse_fields(["meta:json:default=..."])
    with pytest.raises(CliError):
        parse_fields(["due_on:date:default=2026-01-01"])


def test_parse_fields_rejects_unknown_option():
    with pytest.raises(CliError):
        parse_fields(["title:str:wat"])


def test_parse_fields_rejects_enum_default_outside_choices():
    with pytest.raises(CliError):
        parse_fields(["status:enum(draft|published):default=archived"])

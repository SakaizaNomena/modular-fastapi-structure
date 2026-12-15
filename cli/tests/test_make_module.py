from typer.testing import CliRunner

from modular_api_cli.main import app

runner = CliRunner()


def _init_project(tmp_path):
    result = runner.invoke(app, ["init", str(tmp_path / "demo")])
    assert result.exit_code == 0, result.output
    return tmp_path / "demo"


def test_make_module_generates_crud(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--field",
            "title:str",
            "--field",
            "body:text?",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 0, result.output

    module = project / "src" / "modules" / "post"
    assert (module / "model.py").is_file()
    assert (module / "repository.py").is_file()
    assert (module / "router.py").is_file()
    assert (module / "__init__.py").is_file()
    assert (project / "tests" / "test_post.py").is_file()

    model = (module / "model.py").read_text(encoding="utf-8")
    assert '__tablename__ = "posts"' in model
    assert "body: Mapped[str | None]" in model

    router = (module / "router.py").read_text(encoding="utf-8")
    assert 'prefix="/posts"' in router

    repository = (module / "repository.py").read_text(encoding="utf-8")
    assert "from sqlalchemy import func, or_, select" in repository


def test_make_module_advanced_fields_and_constraints(tmp_path):
    project = _init_project(tmp_path)

    result = _run(
        project,
        "product",
        "--field",
        "sku:str(64):unique:index",
        "--field",
        "price:decimal",
        "--field",
        "external_id:uuid",
        "--field",
        "meta:json?",
        "--field",
        "status:enum(draft|published):default=draft",
        "--field",
        "published:bool:default=false",
    )

    assert result.exit_code == 0, result.output

    module = project / "src" / "modules" / "product"
    model = (module / "model.py").read_text(encoding="utf-8")
    assert "from decimal import Decimal" in model
    assert "from typing import Any" in model
    assert "from uuid import UUID" in model
    assert (
        "sku: Mapped[str] = mapped_column("
        "String(64), unique=True, index=True)" in model
    )
    assert "price: Mapped[Decimal] = mapped_column(Numeric(10, 2))" in model
    assert "external_id: Mapped[UUID] = mapped_column(Uuid)" in model
    assert (
        "status: Mapped[str] = mapped_column(String(50), default='draft')"
        in model
    )
    assert (
        "published: Mapped[bool] = mapped_column(Boolean, default=False)"
        in model
    )
    assert (
        "meta: Mapped[dict[str, Any] | None] = "
        "mapped_column(JSON, nullable=True)" in model
    )

    schema = (module / "schema.py").read_text(encoding="utf-8")
    assert "status: Literal['draft', 'published'] = 'draft'" in schema
    assert "published: bool = False" in schema
    assert "meta: dict[str, Any] | None = None" in schema

    router = (module / "router.py").read_text(encoding="utf-8")
    assert (
        'filter_external_id: UUID | None = Query(None, alias="external_id")'
        in router
    )
    assert "filter_status: Literal['draft', 'published'] | None" in router
    assert "filter_meta" not in router

    repository = (module / "repository.py").read_text(encoding="utf-8")
    assert "from sqlalchemy.exc import IntegrityError" in repository
    assert "raise ConflictException(" in repository

    test_file = (project / "tests" / "test_product.py").read_text(
        encoding="utf-8"
    )
    assert "'status': 'draft'" in test_file
    assert "'meta': {'key': 'value'}" in test_file
    assert "duplicate.status_code == 409" in test_file


def test_make_module_skips_unused_or_import(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "counter", "--field", "value:int")
    assert result.exit_code == 0, result.output

    repository = (
        project / "src" / "modules" / "counter" / "repository.py"
    ).read_text(encoding="utf-8")
    assert "from sqlalchemy import func, select" in repository
    assert "or_" not in repository


def test_make_module_interactive_fields(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--no-migrate",
            "--interactive",
        ],
        input="title\nstr\n120\nn\nprice\nfloat\ny\n\n",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "title: Mapped[str] = mapped_column(String(120))" in model
    assert (
        "price: Mapped[float | None] = mapped_column(Float, nullable=True)"
        in model
    )


def test_make_module_interactive_belongs_to(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--no-migrate",
            "--interactive",
        ],
        input=(
            "title\nstr\n120\nn\n"
            "writer\nrelation\nauthors\nbelongs-to\nn\n"
            "\n"
        ),
    )

    assert result.exit_code == 0, result.output
    assert "Available modules: author (authors)" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'author_id: Mapped[int] = mapped_column('
        'ForeignKey("authors.id", ondelete="CASCADE"))' in model
    )
    assert 'writer: Mapped["AuthorModel"] = relationship(backref="posts")' in model
    assert not (project / "tests" / "test_post.py").exists()


def test_make_module_interactive_many_to_many(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "tag", "--field", "name:str")
    assert result.exit_code == 0, result.output

    result = runner.invoke(
        app,
        [
            "make:module",
            "article",
            "--path",
            str(project),
            "--no-migrate",
            "--interactive",
        ],
        input="title\nstr\n\nn\nlabels\nrelation\ntags\nmany-to-many\n\n",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "article" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "articles_tags = Table(" in model
    assert (
        'labels: Mapped[list["TagModel"]] = relationship('
        "secondary=articles_tags)" in model
    )


def test_make_module_interactive_rejects_field(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--no-migrate",
            "--interactive",
            "--field",
            "title:str",
        ],
    )

    assert result.exit_code == 1
    assert "--interactive cannot be combined with --field" in result.output


def test_make_module_refuses_existing_module(tmp_path):
    project = _init_project(tmp_path)
    args = ["make:module", "post", "--path", str(project), "--no-migrate"]

    assert runner.invoke(app, args).exit_code == 0
    result = runner.invoke(app, args)

    assert result.exit_code == 1
    assert "already exists" in result.output


def test_make_module_rejects_invalid_field(tmp_path):
    project = _init_project(tmp_path)

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--field",
            "title:bogus",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 1
    assert "Unknown type" in result.output


def _run(project, *args):
    return runner.invoke(
        app,
        ["make:module", *args, "--path", str(project), "--no-migrate"],
    )


def _create_author(project):
    result = _run(project, "author", "--field", "name:str")
    assert result.exit_code == 0, result.output


def test_make_module_belongs_to_generates_relation(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(
        project,
        "post",
        "--field",
        "title:str",
        "--belongs-to",
        "author",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'author_id: Mapped[int | None] = mapped_column('
        'ForeignKey("authors.id", ondelete="SET NULL"), nullable=True)' in model
    )
    assert 'author: Mapped["AuthorModel | None"] = relationship(backref="posts")' in model
    assert "from src.modules.author.model import AuthorModel" in model

    schema = (project / "src" / "modules" / "post" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "author_id: int | None = None" in schema


def test_make_module_required_belongs_to_skips_test(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(
        project,
        "post",
        "--field",
        "title:str",
        "--belongs-to",
        "author:required",
    )

    assert result.exit_code == 0, result.output
    assert "test file not generated" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'author_id: Mapped[int] = mapped_column('
        'ForeignKey("authors.id", ondelete="CASCADE"))' in model
    )
    assert not (project / "tests" / "test_post.py").exists()


def test_make_module_one_to_one_relation(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(
        project,
        "profile",
        "--field",
        "bio:text?",
        "--belongs-to",
        "author:one-to-one",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "profile" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "unique=True" in model
    assert 'backref=backref("profile", uselist=False)' in model
    assert "from sqlalchemy.orm import Mapped, backref, mapped_column, relationship" in model


def test_make_module_many_to_many_relation(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "tag", "--field", "name:str")
    assert result.exit_code == 0, result.output

    result = _run(
        project,
        "article",
        "--field",
        "title:str",
        "--many-to-many",
        "tag",
    )
    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "article" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "articles_tags = Table(" in model
    assert 'Column("article_id", ForeignKey("articles.id", ondelete="CASCADE")' in model
    assert 'Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE")' in model
    assert "relationship(secondary=articles_tags)" in model


def test_make_module_rejects_missing_relation_target(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "post", "--belongs-to", "author")

    assert result.exit_code == 1
    assert "Module 'author' not found" in result.output
    assert "create it first" in result.output


def test_make_module_rejects_self_relation(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "post", "--belongs-to", "post")

    assert result.exit_code == 1
    assert "cannot relate to itself" in result.output


def test_make_module_rejects_invalid_relation_mode(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "post", "--belongs-to", "author:sideways")

    assert result.exit_code == 1
    assert "Invalid relationship mode 'sideways'" in result.output


def test_make_module_has_many_relation(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(project, "book", "--field", "title:str", "--belongs-to", "author")
    assert result.exit_code == 0, result.output

    result = _run(
        project,
        "author",
        "--field",
        "name:str",
        "--has-many",
        "book",
        "--force",
    )
    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "author" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'books: Mapped[list["BookModel"]] = relationship()' in model
    assert "from src.modules.book.model import BookModel" in model


def test_make_module_has_one_requires_unique_fk(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(project, "post", "--belongs-to", "author")
    assert result.exit_code == 0, result.output

    result = _run(project, "author", "--field", "name:str", "--has-one", "post", "--force")

    assert result.exit_code == 1
    assert "must use a unique 'author_id' for --has-one" in result.output


def test_make_module_requires_init(tmp_path):
    project = tmp_path / "bare"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "bare"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--field",
            "title:str",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 1
    assert "Project is not initialized" in result.output
    assert "modular init" in result.output


def test_make_module_requires_database_config(tmp_path):
    project = _init_project(tmp_path)
    (project / "alembic.ini").unlink()

    result = runner.invoke(
        app,
        [
            "make:module",
            "post",
            "--path",
            str(project),
            "--field",
            "title:str",
            "--no-migrate",
        ],
    )

    assert result.exit_code == 1
    assert "Database is not configured" in result.output
    assert "modular make:db" in result.output

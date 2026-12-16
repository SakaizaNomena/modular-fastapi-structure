from typer.testing import CliRunner

from modular_api_cli.commands import make_module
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
            "writer\nrelation\nauthors\nbelongs-to\nn\ny\n"
            "\n"
        ),
    )

    assert result.exit_code == 0, result.output
    assert "Available modules" in result.output
    assert "[0] author (authors)" in result.output
    assert "[0] str (short text, String default 255)" in result.output
    assert "Do you want to add a new property to Author to allow Author to access Post objects (Author.posts)" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'author_id: Mapped[int] = mapped_column('
        'ForeignKey("authors.id", ondelete="CASCADE"))' in model
    )
    assert 'writer: Mapped["AuthorModel"] = relationship(back_populates="posts")' in model
    author_model = (project / "src" / "modules" / "author" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'posts: Mapped[list["PostModel"]] = relationship(back_populates="writer")' in author_model
    assert not (project / "tests" / "test_post.py").exists()


def test_make_module_interactive_accepts_menu_indices(tmp_path):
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
        input="title\n0\n120\nn\nwriter\n11\n0\n0\nn\ny\n\n",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "title: Mapped[str] = mapped_column(String(120))" in model
    assert (
        'author_id: Mapped[int] = mapped_column('
        'ForeignKey("authors.id", ondelete="CASCADE"))' in model
    )
    assert 'writer: Mapped["AuthorModel"] = relationship(back_populates="posts")' in model


def test_make_module_interactive_many_to_one_alias(tmp_path):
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
        input="title\nstr\n\nn\nwriter\nrelation\nauthors\nmany-to-one\nn\ny\n\n",
    )

    assert result.exit_code == 0, result.output
    assert "[0] belongs-to / many-to-one" in result.output
    assert "[3] has-many / one-to-many" in result.output
    assert "[4] many-to-many (pivot table)" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'author_id: Mapped[int] = mapped_column('
        'ForeignKey("authors.id", ondelete="CASCADE"))' in model
    )
    assert 'writer: Mapped["AuthorModel"] = relationship(back_populates="posts")' in model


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
        input="title\nstr\n\nn\nlabels\nrelation\ntags\nmany-to-many\ny\n\n",
    )

    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "article" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "articles_tags = Table(" in model
    assert (
        'labels: Mapped[list["TagModel"]] = relationship('
        'secondary=articles_tags, back_populates="articles")' in model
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


def test_make_module_updates_existing_module_directly(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "post", "--field", "title:str")
    assert result.exit_code == 0, result.output

    result = _run(project, "post", "--field", "body:text?")
    assert result.exit_code == 0, result.output
    assert "updated" in result.output
    assert "already exists" not in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "title: Mapped[str] = mapped_column(String(255))" in model
    assert "body: Mapped[str | None] = mapped_column(Text, nullable=True)" in model
    assert model.count("title: Mapped[str]") == 1

    schema = (project / "src" / "modules" / "post" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "title: str" in schema
    assert "body: str | None = None" in schema


def test_make_module_update_preserves_fields_options_and_relations(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(
        project,
        "post",
        "--field",
        "title:str(120):unique:index",
        "--field",
        "status:enum(draft|published):default=draft",
        "--belongs-to",
        "author:required",
    )
    assert result.exit_code == 0, result.output

    result = _run(project, "post", "--field", "body:text?")
    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        "title: Mapped[str] = mapped_column("
        "String(120), unique=True, index=True)" in model
    )
    assert (
        "status: Mapped[str] = mapped_column("
        "String(50), default='draft')" in model
    )
    assert 'author_id: Mapped[int] = mapped_column(' in model
    assert 'ForeignKey("authors.id", ondelete="CASCADE")' in model
    assert 'author: Mapped["AuthorModel"] = relationship(back_populates="posts")' in model

    schema = (project / "src" / "modules" / "post" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "status: Literal['draft', 'published'] = 'draft'" in schema
    assert "author_id: int" in schema
    assert "body: str | None = None" in schema


def test_make_module_existing_without_tty_does_not_prompt(tmp_path):
    project = _init_project(tmp_path)
    assert _run(project, "post", "--field", "title:str").exit_code == 0

    result = _run(project, "post")
    assert result.exit_code == 0, result.output
    assert "Column or relation name" not in result.output
    assert "updated" in result.output


def test_make_module_existing_interactive_prompts_for_new_column(tmp_path):
    project = _init_project(tmp_path)
    assert _run(project, "post", "--field", "title:str").exit_code == 0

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
        input="body\ntext\ny\n\n",
    )

    assert result.exit_code == 0, result.output
    assert "Column or relation name" in result.output
    assert "updated" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "title: Mapped[str] = mapped_column(String(255))" in model
    assert "body: Mapped[str | None] = mapped_column(Text, nullable=True)" in model


def test_make_module_update_adds_belongs_to_without_reasking_columns(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "users", "--field", "name:str")
    assert result.exit_code == 0, result.output

    result = _run(project, "posts", "--field", "title:str")
    assert result.exit_code == 0, result.output

    result = _run(project, "posts", "--belongs-to", "user")
    assert result.exit_code == 0, result.output
    assert "Column or relation name" not in result.output

    model = (project / "src" / "modules" / "posts" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "title: Mapped[str] = mapped_column(String(255))" in model
    assert (
        'user_id: Mapped[int | None] = mapped_column('
        'ForeignKey("users.id", ondelete="SET NULL"), nullable=True)' in model
    )
    assert 'user: Mapped["UserModel | None"] = relationship(back_populates="posts")' in model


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
    assert 'author: Mapped["AuthorModel | None"] = relationship(back_populates="posts")' in model
    assert "from src.modules.author.model import AuthorModel" in model

    schema = (project / "src" / "modules" / "post" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "author_id: int | None = None" in schema


def test_make_module_plural_name_normalizes_class_table_and_routes(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "posts", "--field", "title:str")
    assert result.exit_code == 0, result.output

    module = project / "src" / "modules" / "posts"
    assert (module / "model.py").is_file()
    assert (project / "tests" / "test_posts.py").is_file()

    model = (module / "model.py").read_text(encoding="utf-8")
    assert "class PostModel(Base):" in model
    assert '__tablename__ = "posts"' in model
    assert "postses" not in model

    router = (module / "router.py").read_text(encoding="utf-8")
    assert 'prefix="/posts"' in router
    assert 'tags=["Posts"]' in router
    assert "postses" not in router
    assert "post_service" in router


def test_make_module_plural_relation_resolves_target_alias(tmp_path):
    project = _init_project(tmp_path)

    result = _run(project, "users", "--field", "name:str")
    assert result.exit_code == 0, result.output

    users_model = (
        project / "src" / "modules" / "users" / "model.py"
    ).read_text(encoding="utf-8")
    assert "class UserModel(Base):" in users_model
    assert '__tablename__ = "users"' in users_model

    result = _run(
        project,
        "posts",
        "--field",
        "title:str",
        "--belongs-to",
        "user",
    )
    assert result.exit_code == 0, result.output

    model = (project / "src" / "modules" / "posts" / "model.py").read_text(
        encoding="utf-8"
    )
    assert (
        'user_id: Mapped[int | None] = mapped_column('
        'ForeignKey("users.id", ondelete="SET NULL"), nullable=True)' in model
    )
    assert 'user: Mapped["UserModel | None"] = relationship(back_populates="posts")' in model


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
    assert 'author: Mapped["AuthorModel | None"] = relationship(back_populates="profile")' in model
    author_model = (project / "src" / "modules" / "author" / "model.py").read_text(encoding="utf-8")
    assert 'profile: Mapped["ProfileModel | None"] = relationship(' in author_model
    assert 'uselist=False, back_populates="author")' in author_model
    assert "backref" not in model

    author_schema = (project / "src" / "modules" / "author" / "schema.py").read_text(encoding="utf-8")
    assert "from src.modules.profile.schema import ProfileResponse" in author_schema
    assert "profile: ProfileResponse | None = None" in author_schema
    author_repo = (project / "src" / "modules" / "author" / "repository.py").read_text(encoding="utf-8")
    assert "selectinload(AuthorModel.profile)" in author_repo
    assert 'profile=_loaded_relation(model, "profile", None)' in author_repo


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
    assert "relationship(secondary=articles_tags, back_populates=\"articles\")" in model
    tag_model = (project / "src" / "modules" / "tag" / "model.py").read_text(encoding="utf-8")
    assert 'articles: Mapped[list["ArticleModel"]] = relationship(' in tag_model
    assert 'secondary="articles_tags", back_populates="tags"' in tag_model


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
    assert 'books: Mapped[list["BookModel"]] = relationship(back_populates="author")' in model
    assert "from src.modules.book.model import BookModel" in model
    book_model = (project / "src" / "modules" / "book" / "model.py").read_text(encoding="utf-8")
    assert 'author: Mapped["AuthorModel | None"] = relationship(back_populates="books")' in book_model


def test_make_module_has_one_requires_unique_fk(tmp_path):
    project = _init_project(tmp_path)
    _create_author(project)

    result = _run(project, "post", "--belongs-to", "author")
    assert result.exit_code == 0, result.output

    result = _run(project, "author", "--field", "name:str", "--has-one", "post", "--force")

    assert result.exit_code == 1
    assert "must use a unique 'author_id' for --has-one" in result.output


def test_make_module_upgrades_database_before_autogenerate(tmp_path, monkeypatch):
    project = _init_project(tmp_path)
    calls = []

    monkeypatch.setattr(
        make_module,
        "run_in_project",
        lambda root, args: calls.append(args),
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
        ],
    )

    assert result.exit_code == 0, result.output
    assert [call[1:] for call in calls] == [
        ["-m", "alembic", "upgrade", "head"],
        [
            "-m",
            "alembic",
            "revision",
            "--autogenerate",
            "-m",
            "add post module",
        ],
        ["-m", "alembic", "upgrade", "head"],
    ]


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


def test_make_module_belongs_to_updates_target_and_api(tmp_path):
    project = _init_project(tmp_path)

    assert _run(project, "users", "--field", "name:str").exit_code == 0
    result = _run(
        project,
        "posts",
        "--field",
        "title:str",
        "--belongs-to",
        "user",
    )
    assert result.exit_code == 0, result.output

    post_model = (project / "src" / "modules" / "posts" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'user: Mapped["UserModel | None"] = relationship(back_populates="posts")' in post_model

    user_model = (project / "src" / "modules" / "users" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'posts: Mapped[list["PostModel"]] = relationship(back_populates="user")' in user_model
    assert "from src.modules.posts.model import PostModel" in user_model
    assert "from sqlalchemy.orm import" in user_model
    assert "relationship" in user_model.split("from sqlalchemy.orm import", 1)[1].splitlines()[0]

    user_schema = (project / "src" / "modules" / "users" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "from src.modules.posts.schema import PostResponse" in user_schema
    assert "posts: list[PostResponse] = []" in user_schema

    user_entity = (project / "src" / "modules" / "users" / "entity.py").read_text(
        encoding="utf-8"
    )
    assert "from dataclasses import dataclass, field" in user_entity
    assert "posts: list = field(default_factory=list)" in user_entity

    user_repo = (project / "src" / "modules" / "users" / "repository.py").read_text(
        encoding="utf-8"
    )
    assert "from sqlalchemy.orm import selectinload" in user_repo
    assert "selectinload(UserModel.posts)" in user_repo
    assert 'posts=_loaded_relation(model, "posts", [])' in user_repo
    assert "options=[selectinload(UserModel.posts)]" in user_repo
    assert "select(UserModel).options(selectinload(UserModel.posts))" in user_repo


def test_make_module_update_keeps_bidirectional_relation(tmp_path):
    project = _init_project(tmp_path)

    assert _run(project, "users", "--field", "name:str").exit_code == 0
    assert _run(
        project,
        "posts",
        "--field",
        "title:str",
        "--belongs-to",
        "user",
    ).exit_code == 0
    assert _run(project, "posts", "--field", "body:text?").exit_code == 0

    post_model = (project / "src" / "modules" / "posts" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'user: Mapped["UserModel | None"] = relationship(back_populates="posts")' in post_model
    assert "body: Mapped[str | None]" in post_model

    user_model = (project / "src" / "modules" / "users" / "model.py").read_text(
        encoding="utf-8"
    )
    assert user_model.count("posts: Mapped[list[\"PostModel\"]]") == 1
    assert user_model.count("relationship(back_populates=\"user\")") == 1


def test_make_module_has_many_exposes_children_in_api(tmp_path):
    project = _init_project(tmp_path)
    assert _run(project, "authors", "--field", "name:str").exit_code == 0
    assert _run(
        project,
        "books",
        "--field",
        "title:str",
        "--belongs-to",
        "author",
    ).exit_code == 0
    result = _run(
        project,
        "authors",
        "--field",
        "name:str",
        "--has-many",
        "book",
        "--force",
    )
    assert result.exit_code == 0, result.output

    schema = (project / "src" / "modules" / "authors" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "from src.modules.books.schema import BookResponse" in schema
    assert "books: list[BookResponse] = []" in schema

    repository = (project / "src" / "modules" / "authors" / "repository.py").read_text(
        encoding="utf-8"
    )
    assert "selectinload(AuthorModel.books)" in repository
    assert 'books=_loaded_relation(model, "books", [])' in repository

    book_model = (project / "src" / "modules" / "books" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'author: Mapped["AuthorModel | None"] = relationship(back_populates="books")' in book_model


def test_make_module_interactive_declines_inverse_relation(tmp_path):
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
            "writer\nrelation\nauthors\nbelongs-to\nn\nn\n"
            "\n"
        ),
    )

    assert result.exit_code == 0, result.output
    assert "Do you want to add a new property to Author to allow Author to access Post objects (Author.posts)" in result.output

    model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'writer: Mapped["AuthorModel"] = relationship()' in model
    assert "back_populates" not in model

    author_model = (project / "src" / "modules" / "author" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "posts:" not in author_model
    assert "back_populates" not in author_model

    author_schema = (project / "src" / "modules" / "author" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "PostResponse" not in author_schema
    assert "posts" not in author_schema

    assert _run(project, "post", "--field", "body:text?").exit_code == 0
    updated_model = (project / "src" / "modules" / "post" / "model.py").read_text(
        encoding="utf-8"
    )
    assert 'writer: Mapped["AuthorModel"] = relationship()' in updated_model
    assert "back_populates" not in updated_model


def test_make_module_updates_many_to_many_inverse_without_duplicating_table(tmp_path):
    project = _init_project(tmp_path)
    assert _run(project, "tags", "--field", "name:str").exit_code == 0
    assert _run(
        project,
        "articles",
        "--field",
        "title:str",
        "--many-to-many",
        "tag",
    ).exit_code == 0

    result = _run(project, "tags")
    assert result.exit_code == 0, result.output

    tag_model = (project / "src" / "modules" / "tags" / "model.py").read_text(
        encoding="utf-8"
    )
    assert "articles_tags = Table(" not in tag_model
    assert (
        'articles: Mapped[list["ArticleModel"]] = relationship('
        'secondary="articles_tags", back_populates="tags")' in tag_model
    )

    article_model = (project / "src" / "modules" / "articles" / "model.py").read_text(
        encoding="utf-8"
    )
    assert article_model.count("articles_tags = Table(") == 1

    tag_schema = (project / "src" / "modules" / "tags" / "schema.py").read_text(
        encoding="utf-8"
    )
    assert "from src.modules.articles.schema import ArticleResponse" in tag_schema
    assert "articles: list[ArticleResponse] = []" in tag_schema

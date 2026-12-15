# modular-api-cli

CLI de scaffolding pour generer des projets FastAPI modulaires avec SQLAlchemy,
Alembic et une authentification JWT optionnelle.

## Installation

### Dans un projet existant (recommande)

Depuis la racine du projet qui contient le dossier `cli/` :

```bash
uv add --dev ./cli
uv run modular --help
```

`uv add --dev ./cli` doit etre lance depuis la racine du depot, pas depuis
`cli/`. Une fois la CLI installee dans le projet, toutes les commandes
s'executent avec `uv run modular ...` (ou `modular ...` si le `.venv` est
active) :

```bash
uv run modular make:email
```

Pour utiliser la CLI dans un autre projet, donnez le chemin absolu vers `cli/` :

```bash
cd /chemin/vers/mon-projet
uv add --dev /chemin/vers/modular-fastapi-structure/cli
uv run modular --help
```

> N'utilisez pas `uv modular ...` : `uv` attend une sous-commande `uv`
> (`uv run`, `uv add`, etc.). La bonne commande est `uv run modular ...`.

### Installation globale

Pour rendre `modular` disponible partout :

```bash
uv tool install ./cli
modular --help
```

### Depuis les sources (developpement)

Depuis la racine du depot :

```bash
PYTHONPATH=cli/src uv run --project cli python -m modular_api_cli --help
```

## Guide de demarrage

1. Installer la CLI dans le projet :

```bash
uv add --dev ./cli
uv run modular list
```

2. Generer un nouveau projet :

```bash
uv run modular init mon-api --name "Mon API" --db sqlite
```

`init` cree `.env`, la configuration Alembic et le endpoint `/health`. Sans
`--db`, l'installation des dependances n'est pas lancee automatiquement. Avec
une base explicite (`--db sqlite`, `--db postgres`, etc.), `uv sync` est lance
sauf avec `--no-install`.

3. Utiliser la CLI dans le projet genere :

```bash
cd mon-api
uv add --dev /chemin/vers/modular-fastapi-structure/cli
uv run modular make:email
uv run modular make:upload
uv run modular make:cache
uv run modular make:queue
uv run modular make:seed
uv run modular make:docker
uv run modular make:auth
uv run modular make:module post --field title:str --field body:text?
uv run fastapi dev main.py
```

4. Verifier le projet :

```bash
uv run modular list
uv run modular doctor
uv run pytest tests/test_email.py -q
```

## Commandes

Les exemples ci-dessous utilisent `modular`. Si vous avez installe la CLI avec
`uv add --dev ./cli`, remplacez `modular` par `uv run modular`, par exemple :
`uv run modular make:email`.

### `list`

Liste toutes les commandes avec un resume et un exemple.

```bash
modular list
modular list --no-examples
```

`modular --help` affiche aussi la liste, et `modular <commande> --help` affiche
l'aide detaillee.

### `init`

```bash
modular init mon-api --name "Mon API" --db sqlite
modular init mon-api --db postgres --no-install
```

Genere un projet pret a lancer, avec `.env`, Alembic, `/health` et la
configuration de la base choisie.

### `make:db`

Ajoute ou remplace la configuration SQLAlchemy/Alembic d'un projet existant.

```bash
modular make:db --db postgres
modular make:db --url "postgresql+asyncpg://user:pass@host/db" --no-install
```

### `make:module`

```bash
modular make:module post --field title:str --field body:text?
modular make:module post --interactive
modular make:module comment --field body:text --belongs-to post
```

Types disponibles :

| Type | Exemple | Rendu |
| --- | --- | --- |
| `str` | `title:str(120)` | `String(120)` / `str` |
| `text` | `body:text` | `Text` / `str` |
| `int` | `views:int` | `Integer` / `int` |
| `float` | `rating:float` | `Float` / `float` |
| `bool` | `published:bool` | `Boolean` / `bool` |
| `date` | `published_on:date` | `Date` / `date` |
| `datetime` | `starts_at:datetime` | `DateTime(timezone=True)` / `datetime` |
| `uuid` | `external_id:uuid` | `Uuid` / `UUID` |
| `decimal` | `price:decimal` | `Numeric(10, 2)` / `Decimal` |
| `json` | `meta:json?` | `JSON` / `dict[str, Any]` |
| `enum` | `status:enum(draft|published)` | `String(50)` / `Literal[...]` |

Ajoute `?` au type pour un champ nullable (`body:text?`).

Options de champ :

- `unique` : contrainte d'unicite; les conflits renvoient `409`.
- `index` : index SQL.
- `default=...` : valeur par defaut du modele et du schema de creation.
- `default=` est supporte pour `str`, `text`, `enum`, `int`, `float`, `decimal`
  et `bool`. Pour `enum`, la valeur doit etre un des choix.
- `enum` est stocke en `String` avec un `Literal` Pydantic, sans contrainte CHECK.
- `json` n'est pas filtrable par query string.

Exemples :

```bash
modular make:module product \
  --field "sku:str(64):unique:index" \
  --field price:decimal \
  --field "external_id:uuid" \
  --field "meta:json?" \
  --field "status:enum(draft|published):default=draft" \
  --field "published:bool:default=false"
```

Les listes generent une pagination, une recherche texte, des filtres exacts et
un tri (`?offset=0&limit=10&search=foo&sort=-id`). Exemple de filtre :
`?status=draft&price=19.99`.

### `make:auth`

Genere les modules `users`, `roles` et `auth`, puis installe `pwdlib[argon2]`
et `pyjwt` (sauf avec `--no-install`). Le role `user` est cree automatiquement.
Le CRUD `/api/v1/roles/` est protege par le role `admin`.

```bash
modular make:auth
```

### `make:email`

Genere un service d'envoi d'emails (`src/core/email.py`), ses tests et les
variables SMTP dans `.env` et `.env.example`, sans ecraser les valeurs deja
presentes. Installe `aiosmtplib` avec `uv` sauf avec `--no-install`.

```bash
# depuis la racine du projet
uv add --dev ./cli
uv run modular make:email
```

Ou, si la CLI est deja installee dans le projet : `uv run modular make:email`.
Pour tester la generation dans un autre dossier :

```bash
uv run modular make:email --path /chemin/vers/le/projet
cd /chemin/vers/le/projet
uv run pytest tests/test_email.py -q
```

Options utiles : `--no-install` (ne pas ajouter `aiosmtplib`), `--force`
(regenerer les fichiers), `--dry-run` (afficher sans ecrire).

Variables ajoutees : `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
`SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`, `SMTP_USE_SSL` et
`SMTP_TIMEOUT`. Utiliser soit `SMTP_STARTTLS=true`, soit `SMTP_USE_SSL=true`,
pas les deux.

```python
from src.core.email import EmailService

await EmailService().send_email(
    to="user@example.com",
    subject="Hello",
    body="Message",
    html="<p>Message</p>",
)
```

### `make:upload`

Genere un service de stockage (`src/core/storage.py`), ses tests et la
configuration dans `.env` / `.env.example`. Deux backends sont disponibles :

```bash
uv run modular make:upload
uv run modular make:upload --backend s3
uv run modular make:upload --path /chemin/vers/le/projet
```

- `--backend local` (defaut) : stockage dans `UPLOAD_DIR`, ajout de `uploads/`
  au `.gitignore`, aucune dependance supplementaire.
- `--backend s3` : stockage compatible S3, installation de `boto3` sauf avec
  `--no-install`, variables `S3_BUCKET`, `S3_REGION`, `S3_ENDPOINT_URL`,
  `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` et `S3_PUBLIC_URL`.

Variables communes : `UPLOAD_BACKEND`, `UPLOAD_DIR`, `UPLOAD_BASE_URL`,
`UPLOAD_MAX_SIZE_MB`, `UPLOAD_ALLOWED_EXTENSIONS`. Les valeurs deja presentes
dans `.env` ne sont pas ecrasees. Options : `--force`, `--dry-run`,
`--no-install`.

```python
from fastapi.staticfiles import StaticFiles
from src.core.storage import StorageService

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

stored = await StorageService().save(
    b"...",
    "photo.png",
    content_type="image/png",
)
print(stored.url)
```

### `make:cache`

Genere un service de cache Redis (`src/core/cache.py`), ses tests et les
variables de configuration dans `.env` / `.env.example`. Installe `redis` avec
`uv` sauf avec `--no-install`.

```bash
uv run modular make:cache
uv run modular make:cache --path /chemin/vers/le/projet
```

Variables ajoutees : `REDIS_URL`, `CACHE_PREFIX`, `CACHE_DEFAULT_TTL` et
`CACHE_ENABLED`. Les valeurs deja presentes dans `.env` ne sont pas ecrasees.
Options : `--force`, `--dry-run`, `--no-install`.

```python
from src.core.cache import CacheService

cache = CacheService()

await cache.set("user:1", "Alice", ttl=60)
await cache.set_json("profile:1", {"name": "Alice"})

value = await cache.get("user:1")
profile = await cache.get_json("profile:1")

async def load_profile():
    return {"name": "Alice"}

profile = await cache.get_or_set_json("profile:1", load_profile, ttl=60)
```

Valeurs par defaut : `CACHE_PREFIX=app`, `CACHE_DEFAULT_TTL=300` (secondes,
`0` desactive l'expiration) et `CACHE_ENABLED=true`. Avec
`CACHE_ENABLED=false`, les operations de cache sont des no-op.

### `make:seed`

Genere `src/database/seed.py` et `tests/test_seed.py`. Le script insere des
donnees de demonstration dans les tables vides, respecte les cles etrangeres et
les colonnes `unique`, et ignore les tables qui contiennent deja des lignes
(relance idempotente).

```bash
uv run modular make:seed
uv run python -m src.database.seed
```

Le script applique les migrations puis affiche le nombre de lignes creees par
table. Options : `--force`, `--dry-run`.

### `make:queue`

Genere un service de file de taches arq (`src/core/queue.py`), un worker
(`src/worker.py`), ses tests et les variables `REDIS_URL`, `QUEUE_NAME`,
`QUEUE_ENABLED` dans `.env` / `.env.example`. Installe `arq` avec `uv` sauf
avec `--no-install`.

```bash
uv run modular make:queue
```

```python
from src.core.queue import QueueService

job_id = await QueueService().enqueue("example_task", "hello")
```

Lancer le worker dans un autre terminal :

```bash
uv run arq src.worker.WorkerSettings
```

Options : `--force`, `--dry-run`, `--no-install`. `QUEUE_ENABLED=false`
desactive l'enqueue. Le worker expose `ping` et `example_task` comme exemples a
etendre dans `src/worker.py`.

### `make:docker`

Genere `Dockerfile`, `.dockerignore` et `docker-compose.yml` pour le projet :

```bash
uv run modular make:docker
uv run modular make:docker --path /chemin/vers/le/projet
```

La base de donnees est detectee depuis `DATABASE_URL` dans `.env` (ou forcee
avec `--db sqlite|postgres|mysql|mariadb|mssql|oracle`). Un service `db` avec
healthcheck et volume persistant est ajoute pour SQLite, PostgreSQL, MySQL et
MariaDB. Un service Redis est ajoute automatiquement si `src/core/cache.py` ou
`src/core/queue.py` existe (ou avec `--redis`, desactive avec `--no-redis`). Un volume `uploads`
est ajoute si `make:upload` est en backend local. Options : `--force`,
`--dry-run`.

```bash
docker compose up --build
docker compose down
```

### `make:admin`

```bash
modular make:admin
```

Demande l'email puis le mot de passe (saisie masquee), cree le role `admin` si
necessaire, puis cree ou promeut l'utilisateur.

### Migrations

```bash
modular make:migration "add post module"
modular migrate
modular migrate abc123
modular rollback 1
```

### `doctor`

```bash
modular doctor
```

Verifie le projet, la base, `.env`, le `.venv`, les dependances et les
migrations en attente.

### `upgrade`

Met a niveau l'outillage d'un projet existant sans ecraser les fichiers
personnalises :

```bash
modular upgrade
modular upgrade --dry-run
```

La commande ajoute `ruff` et `pre-commit` aux dependances de dev, cree le
fichier `.pre-commit-config.yaml` et le `README.md` s'ils manquent, et ajoute
la configuration Ruff si elle est absente.

## Tests du projet genere

```bash
uv run pytest
TEST_DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db" \
  uv run pytest
```

## Developpement

```bash
cd cli
uv sync
uv run pytest -q
```

## Environnement Python du projet

Les commandes qui executent du code dans le projet genere utilisent le
`.venv` du projet. Si aucun `.venv` n'existe, lancez `uv sync` ou definissez
`MODULAR_PYTHON=/chemin/vers/python`.

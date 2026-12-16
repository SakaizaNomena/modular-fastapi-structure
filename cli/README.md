# modular-api-cli

CLI de scaffolding pour générer des projets FastAPI modulaires avec SQLAlchemy,
Alembic et une authentification JWT optionnelle.

- Paquet PyPI : `modular-api-cli`
- Commande : `modular`

## Prérequis

- Python 3.12 ou supérieur
- `uv` pour installer les dépendances des projets générés
- Docker et Docker Compose pour `make:docker` (optionnel)

## Installation

### Depuis PyPI (recommandé)

```bash
pip install modular-api-cli
modular --help
```

Avec `uv`, vous pouvez aussi installer la CLI globalement :

```bash
uv tool install modular-api-cli
modular --help
```

### Dans un projet

Pour ajouter la CLI aux dépendances de développement d'un projet :

```bash
uv add --dev modular-api-cli
uv run modular --help
```

Si la CLI est installée avec `pip` ou `uv tool install`, utilisez directement
`modular`. Si elle est ajoutée au projet avec `uv add`, utilisez
`uv run modular`.

> N'utilisez pas `uv modular ...` : `uv` attend une sous-commande comme
> `uv run` ou `uv add`. Utilisez `modular ...` ou `uv run modular ...`.

## Guide de démarrage

### 1. Vérifier l'installation

```bash
modular list
```

### 2. Générer un projet

Placez-vous dans le dossier racine (vide) du projet, puis lancez :

```bash
modular init
uv run fastapi dev main.py
```

Le nom du projet est déduit du nom du dossier courant. Un menu numéroté coloré
(style Symfony) s'affiche pour choisir la base de données : cliquez sur un
choix avec la souris, ou tapez son numéro (`2`) ou son nom (`mysql`) puis
`Entrée`. `Entrée` seul sélectionne SQLite. Pour générer dans un
sous-dossier, passez son nom : `modular init mon-api`. Si le dossier courant
n'est pas vide, ajoutez `--force`.

`init` crée `.env`, la configuration Alembic et l'endpoint `/health`. Le
pilote de la base choisie est installé automatiquement avec `uv`, sauf avec
`--no-install`. Sans terminal interactif et sans `--db`, la base par défaut est
SQLite.

### 3. Générer les services

```bash
modular make:auth
modular make:email
modular make:upload
modular make:cache
modular make:queue
modular make:seed
modular make:docker
```

### 4. Lancer et tester le projet

```bash
uv run fastapi dev main.py
uv run pytest
```

## Commandes

Les commandes acceptent généralement `--path` pour cibler un autre projet :

```bash
modular make:email --path /chemin/vers/le/projet
```

### `list`

Liste toutes les commandes avec un résumé et un exemple.

```bash
modular list
modular list --no-examples
```

`modular --help` affiche aussi la liste, et `modular <commande> --help` affiche
l'aide détaillée.

### `init`

```bash
modular init
modular init mon-api
modular init --db postgres --no-install
```

Génère un projet prêt à lancer, avec `.env`, Alembic, `/health` et la
configuration de la base choisie. Sans argument, le projet est généré dans le
dossier courant et son nom est déduit du dossier. Sans `--db`, un menu
numéroté coloré (style Symfony) permet de choisir la base avec la souris ou
au clavier en tapant son numéro ou son nom puis `Entrée`. Utilisez
`--no-interaction` pour désactiver le menu.

### `make:db`

Ajoute ou remplace la configuration SQLAlchemy/Alembic d'un projet existant.
Sans `--db`, un menu numéroté coloré (style Symfony) permet également de
choisir la base à la souris ou au clavier.

```bash
modular make:db
modular make:db --db postgres
modular make:db --url "postgresql+asyncpg://user:pass@host/db" --no-install
```

### `make:module`

```bash
modular make:module post --field title:str --field body:text?
modular make:module post --interactive
modular make:module comment --field body:text --belongs-to post
```

Si le module existe déjà, la commande le met à jour directement : les colonnes
et relations existantes sont conservées, puis le CLI demande le nom de la
nouvelle colonne ou relation à ajouter (ou utilise les `--field` et relations
fournis). Les colonnes existantes ne sont pas redemandées. `--force` régénère
à la place le module à partir des seuls champs fournis. En mode interactif, le
type de champ, le module cible et le type de relation s'affichent en listes
cliquables (pour les relations : belongs-to/many-to-one, one-to-one, has-one,
has-many/one-to-many, many-to-many), avec saisie clavier en secours.

En mode interactif, après le choix du type de relation et des critères
(nullable, etc.), le CLI demande comme Symfony MakerBundle s'il faut ajouter
la propriété inverse dans le module cible, par exemple :
`Do you want to add a new property to User to allow User to access Post objects (User.posts)?`.
La réponse par défaut est oui. Si vous répondez non, la relation reste
unidirectionnelle côté module courant.

Quand la relation est bidirectionnelle, la propriété inverse et
`back_populates` sont ajoutés dans le modèle cible (par exemple `User.posts`
pour un `Post.user` many-to-one). La clé étrangère reste sur le côté
propriétaire, et le côté inverse est aussi chargé et exposé dans l'API
(`selectinload`, réponse imbriquée : `GET /api/v1/users/{id}` renvoie par
exemple `posts`, tandis qu'un parent généré avec `--has-many` expose `books`).
Les options non interactives `--belongs-to`, `--has-one`, `--has-many` et
`--many-to-many` créent une relation bidirectionnelle par défaut.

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

Ajoutez `?` au type pour un champ nullable (`body:text?`).

Options de champ :

- `unique` : contrainte d'unicité ; les conflits renvoient `409`.
- `index` : index SQL.
- `default=...` : valeur par défaut du modèle et du schéma de création.
- `default=` est supporté pour `str`, `text`, `enum`, `int`, `float`, `decimal`
  et `bool`. Pour `enum`, la valeur doit être l'un des choix.
- `enum` est stocké en `String` avec un `Literal` Pydantic, sans contrainte CHECK.
- `json` n'est pas filtrable par query string.

Exemple :

```bash
modular make:module product \
  --field "sku:str(64):unique:index" \
  --field price:decimal \
  --field "external_id:uuid" \
  --field "meta:json?" \
  --field "status:enum(draft|published):default=draft" \
  --field "published:bool:default=false"
```

Les listes génèrent une pagination, une recherche texte, des filtres exacts et
un tri (`?offset=0&limit=10&search=foo&sort=-id`). Exemple de filtre :
`?status=draft&price=19.99`.

### `make:auth`

Génère les modules `users`, `roles` et `auth`, puis installe `pwdlib[argon2]`
et `pyjwt` (sauf avec `--no-install`). Le rôle `user` est créé automatiquement.
Le CRUD `/api/v1/roles/` est protégé par le rôle `admin`.

```bash
modular make:auth
```

### `make:email`

Génère un service d'envoi d'emails (`src/core/email.py`), ses tests et les
variables SMTP dans `.env` et `.env.example`, sans écraser les valeurs déjà
présentes. Installe `aiosmtplib` avec `uv` sauf avec `--no-install`.

```bash
modular make:email
modular make:email --path /chemin/vers/le/projet
```

Options utiles : `--no-install` (ne pas ajouter `aiosmtplib`), `--force`
(régénérer les fichiers), `--dry-run` (afficher sans écrire).

Variables ajoutées : `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`,
`SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`, `SMTP_USE_SSL` et
`SMTP_TIMEOUT`. Utilisez soit `SMTP_STARTTLS=true`, soit `SMTP_USE_SSL=true`,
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

Génère un service de stockage (`src/core/storage.py`), ses tests et la
configuration dans `.env` / `.env.example`. Deux backends sont disponibles :

```bash
modular make:upload
modular make:upload --backend s3
modular make:upload --path /chemin/vers/le/projet
```

- `--backend local` (défaut) : stockage dans `UPLOAD_DIR`, ajout de `uploads/`
  au `.gitignore`, aucune dépendance supplémentaire.
- `--backend s3` : stockage compatible S3, installation de `boto3` sauf avec
  `--no-install`, variables `S3_BUCKET`, `S3_REGION`, `S3_ENDPOINT_URL`,
  `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` et `S3_PUBLIC_URL`.

Variables communes : `UPLOAD_BACKEND`, `UPLOAD_DIR`, `UPLOAD_BASE_URL`,
`UPLOAD_MAX_SIZE_MB`, `UPLOAD_ALLOWED_EXTENSIONS`. Les valeurs déjà présentes
dans `.env` ne sont pas écrasées. Options : `--force`, `--dry-run`,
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

Génère un service de cache Redis (`src/core/cache.py`), ses tests et les
variables de configuration dans `.env` / `.env.example`. Installe `redis` avec
`uv` sauf avec `--no-install`.

```bash
modular make:cache
modular make:cache --path /chemin/vers/le/projet
```

Variables ajoutées : `REDIS_URL`, `CACHE_PREFIX`, `CACHE_DEFAULT_TTL` et
`CACHE_ENABLED`. Les valeurs déjà présentes dans `.env` ne sont pas écrasées.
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

Valeurs par défaut : `CACHE_PREFIX=app`, `CACHE_DEFAULT_TTL=300` (secondes,
`0` désactive l'expiration) et `CACHE_ENABLED=true`. Avec
`CACHE_ENABLED=false`, les opérations de cache sont des no-op.

### `make:seed`

Génère `src/database/seed.py` et `tests/test_seed.py`. Le script insère des
données de démonstration dans les tables vides, respecte les clés étrangères et
les colonnes `unique`, et ignore les tables qui contiennent déjà des lignes
(relance idempotente).

```bash
modular make:seed
uv run python -m src.database.seed
```

Le script applique les migrations puis affiche le nombre de lignes créées par
table. Options : `--force`, `--dry-run`.

### `make:queue`

Génère un service de file de tâches arq (`src/core/queue.py`), un worker
(`src/worker.py`), ses tests et les variables `REDIS_URL`, `QUEUE_NAME`,
`QUEUE_ENABLED` dans `.env` / `.env.example`. Installe `arq` avec `uv` sauf
avec `--no-install`.

```bash
modular make:queue
```

```python
from src.core.queue import QueueService

job_id = await QueueService().enqueue("example_task", "hello")
```

Lancez le worker dans un autre terminal :

```bash
uv run arq src.worker.WorkerSettings
```

Options : `--force`, `--dry-run`, `--no-install`. `QUEUE_ENABLED=false`
désactive l'enqueue. Le worker expose `ping` et `example_task` comme exemples à
étendre dans `src/worker.py`.

### `make:docker`

Génère `Dockerfile`, `.dockerignore` et `docker-compose.yml` pour le projet :

```bash
modular make:docker
modular make:docker --path /chemin/vers/le/projet
```

La base de données est détectée depuis `DATABASE_URL` dans `.env` (ou forcée
avec `--db sqlite|postgres|mysql|mariadb|mssql|oracle`). Un service `db` avec
healthcheck et volume persistant est ajouté pour SQLite, PostgreSQL, MySQL et
MariaDB. Un service Redis est ajouté automatiquement si `src/core/cache.py` ou
`src/core/queue.py` existe (ou avec `--redis`, désactivé avec `--no-redis`). Un
volume `uploads` est ajouté si `make:upload` est en backend local. Options :
`--force`, `--dry-run`.

```bash
docker compose up --build
docker compose down
```

### `make:admin`

```bash
modular make:admin
```

Demande l'email puis le mot de passe (saisie masquée), crée le rôle `admin` si
nécessaire, puis crée ou promeut l'utilisateur.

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

Vérifie le projet, la base, `.env`, le `.venv`, les dépendances et les
migrations en attente.

### `upgrade`

Met à niveau l'outillage d'un projet existant sans écraser les fichiers
personnalisés :

```bash
modular upgrade
modular upgrade --dry-run
```

La commande ajoute `ruff` et `pre-commit` aux dépendances de dev, crée le
fichier `.pre-commit-config.yaml` et le `README.md` s'ils manquent, et ajoute
la configuration Ruff si elle est absente.

## Tests du projet généré

```bash
uv run pytest
TEST_DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/db" \
  uv run pytest
```

## Développement de la CLI

```bash
cd cli
uv sync
uv run pytest -q
```

Pour lancer la CLI depuis les sources, sans installation :

```bash
PYTHONPATH=cli/src uv run --project cli python -m modular_api_cli --help
```

## Environnement Python du projet

Les commandes qui exécutent du code dans le projet généré utilisent le
`.venv` du projet. Si aucun `.venv` n'existe, lancez `uv sync` ou définissez
`MODULAR_PYTHON=/chemin/vers/python`.

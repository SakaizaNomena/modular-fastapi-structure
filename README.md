Ce projet est une API développée avec **FastAPI**, reposant sur une architecture modulaire inspirée de **NestJS et Symfony**. Elle intègre une structure de base de données avec gestion des relations entre les entités. Cette architecture facilite la maintenance, favorise la réutilisabilité du code et permet une excellente évolutivité (*scalabilité*).

## Base de données (Alembic)

Les migrations sont gérées avec Alembic, configuré pour SQLAlchemy async et la variable `DATABASE_URL` de `.env`.

`alembic upgrade head` est appliqué automatiquement au démarrage de l'application, en dev comme en prod : `uv run fastapi dev` (ou `uv run fastapi run`) suffit pour lancer le projet avec un schéma à jour.

Pour faire évoluer le schéma :

```bash
uv run alembic revision --autogenerate -m "msg"    # créer une migration après un changement de modèle
uv run alembic upgrade head                        # appliquer les migrations manuellement (optionnel)
uv run alembic downgrade -1                        # revenir en arrière d'une migration
```

Après avoir ajouté un modèle, pense à l'importer dans `src/database/models.py` pour que l'autogénération le détecte.

## CLI de scaffolding

Le dossier `cli/` contient `modular-api-cli`, utilisé pour générer ce projet et
ses modules. Voir `cli/README.md` pour l'installation et les commandes.

```bash
modular doctor
modular make:module post --field title:str --field body:text?
modular make:auth
modular make:admin
```

Le CLI génère aussi la configuration `ruff`, `pre-commit`, les migrations
Alembic et un workflow CI avec SQLite et PostgreSQL.
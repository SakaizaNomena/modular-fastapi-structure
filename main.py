import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.routes import api_router
from src.core.config import settings
from src.database.connection import engine
from src.database.migrations import run_migrations


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Applique les migrations Alembic au démarrage (dev et prod).
    await asyncio.to_thread(run_migrations)

    yield

    await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    lifespan=lifespan
)

# Enregistrement des routes
app.include_router(
    api_router,
    prefix="/api/v1",
)




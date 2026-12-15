import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from src.api.routes import api_router
from src.core.config import settings
from src.core.exceptions import AppException
from src.database.connection import engine
from src.database.migrations import run_migrations


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crée le dossier de stockage local des images s'il n'existe pas.
    await asyncio.to_thread(
        Path(settings.UPLOAD_DIR).mkdir,
        parents=True,
        exist_ok=True,
    )

    # Applique les migrations Alembic au démarrage (dev et prod).
    await asyncio.to_thread(run_migrations)

    yield

    await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    lifespan=lifespan
)


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
    )

# Enregistrement des routes
app.include_router(
    api_router,
    prefix="/api/v1",
)




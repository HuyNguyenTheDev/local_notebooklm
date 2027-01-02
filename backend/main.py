"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.core.config import get_settings
from backend.core.csrf import check_origin
from backend.core.db import get_engine
from backend.infra import checkpoints, qdrant, tracing
from backend.infra.queue import broker
from backend.infra.storage import StorageError
from backend.modules.auth.router import router as auth_router
from backend.modules.chat.router import router as chat_router
from backend.modules.documents.router import router as documents_router
from backend.modules.study.quiz_router import router as quiz_router
from backend.modules.study.router import router as study_router
from backend.modules.usage.router import router as usage_router
from backend.modules.workspaces.router import router as workspaces_router

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await broker.startup()
    await checkpoints.get_pool().open()
    tracing.connect()
    yield
    await tracing.disconnect()
    await broker.shutdown()
    await checkpoints.get_pool().close()
    await qdrant.get_client().close()
    await get_engine().dispose()


app = FastAPI(
    title="CiteMate Backend",
    version="3.0.0",
    lifespan=lifespan,
    dependencies=[Depends(check_origin)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(workspaces_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(study_router)
app.include_router(quiz_router)
app.include_router(usage_router)


@app.exception_handler(StorageError)
async def storage_unavailable(_request: Request, exc: StorageError) -> JSONResponse:
    logger.error("File storage failed: %s", exc)
    return JSONResponse({"detail": "File storage is unavailable"}, status_code=503)


@app.get("/")
async def health_check() -> dict:
    return {"status": "ok", "version": app.version}

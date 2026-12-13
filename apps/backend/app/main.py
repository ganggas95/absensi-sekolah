from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.api import router as api_router
from app.api.version import app_version
from app.core.config import get_settings
from app.core.face import (
    FaceEngineUnavailable,
    FaceValidationError,
    engine_name,
    engine_status,
    validate_engine_configuration,
    warmup,
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Refuse to start the stub engine outside the isolated E2E stack.
    validate_engine_configuration(settings)
    if settings.face_warmup_on_startup:
        await run_in_threadpool(warmup)
    yield


app = FastAPI(title="Absensi Siswa SMPI", version=app_version(), lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.exception_handler(FaceValidationError)
async def face_validation_error_handler(
    _: Request, exc: FaceValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422, content={"detail": exc.message, "code": exc.code}
    )


@app.exception_handler(FaceEngineUnavailable)
async def face_engine_unavailable_handler(
    _: Request, exc: FaceEngineUnavailable
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": exc.message, "code": "FACE_ENGINE_UNAVAILABLE"},
    )


@app.get("/health")
@app.get("/api/v1/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "absensi-sekolah", "version": app_version()}


@app.get("/health/face")
@app.get("/api/v1/health/face")
def health_face() -> dict[str, str]:
    return {"status": engine_status(), "engine": engine_name()}

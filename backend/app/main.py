import asyncio
from contextlib import asynccontextmanager

from app.api.documents import router as documents_router
from app.jobs.documents import process, resume
from app.services import storage
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from app.auth.limits import check_request
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.learning import router as learning_router
from app.api.analytics import router as analytics_router
from app.api.conversations import router as conversations_router
from app.api.auth import router as auth_router

from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.config import CORS_ORIGINS, ENVIRONMENT
from app.services.preflight import verify_production

@asynccontextmanager
async def lifespan(application):
    if ENVIRONMENT == "production":
        verify_production()
    pending = await asyncio.to_thread(resume)

    async def recover():
        for key in pending:
            await asyncio.to_thread(process, key)

    recovery = asyncio.create_task(recover())
    try:
        yield
    finally:
        await recovery


app = FastAPI(
    lifespan=lifespan,
    title="RAG Study Assistant"
)

@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    if isinstance(exc, IntegrityError):
        return JSONResponse({"detail": "Database constraint conflict."}, status_code=409)
    return JSONResponse({"detail": "Database unavailable."}, status_code=503)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Never echo validation inputs, which may include passwords or reset links.
    return JSONResponse({"detail": "Invalid input. Check your details and try again."}, status_code=422)


@app.middleware("http")
async def security(request, call_next):
    if request.url.path != "/health":
        try:
            check_request(request)
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
    if request.url.path.rstrip("/") == "/upload":
        length = request.headers.get("content-length", "0")
        if not length.isdecimal() or len(length) > 12 or int(length) > storage.LIMIT + 65536:
            return JSONResponse({"detail": "Upload exceeds the size limit."}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)

# Existing RAG routes
app.include_router(router)
app.include_router(documents_router)
app.include_router(conversations_router)
app.include_router(learning_router)
app.include_router(analytics_router)

# Authentication routes
app.include_router(auth_router)


@app.get("/health")
def health():
    return {"status": "ok"}

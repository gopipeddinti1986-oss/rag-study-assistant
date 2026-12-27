from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.auth import router as auth_router

from app.database.database import engine
from app.database.models import Base
from app.config import CORS_ORIGINS

app = FastAPI(
    title="RAG Study Assistant"
)

Base.metadata.create_all(bind=engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Existing RAG routes
app.include_router(router)

# Authentication routes
app.include_router(auth_router)


@app.get("/health")
def health():
    return {"status": "ok"}

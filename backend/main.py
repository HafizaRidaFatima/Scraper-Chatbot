from contextlib import asynccontextmanager
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.database import models
from backend.database.connection import engine
from backend.routes.chat import router as chat_router
from backend.routes.history import router as history_router
from backend.routes.login import router as login_router
from backend.routes.scraper import router as scraper_router
from backend.routes.voice import router as voice_router

for output_stream in (sys.stdout, sys.stderr):
    if hasattr(output_stream, "reconfigure"):
        output_stream.reconfigure(errors="backslashreplace")

ALLOWED_ORIGINS = [
    "http://localhost:8501",
    "http://127.0.0.1:8501",
    "null",  # sirf dev ke liye: Streamlit iframe (components.html) Origin: null bhejta hai
]

SCHEMA_MIGRATIONS = [
    """
    ALTER TABLE sites
        ADD COLUMN IF NOT EXISTS user_id INTEGER,
        ADD COLUMN IF NOT EXISTS mode VARCHAR NOT NULL DEFAULT 'specific',
        ADD COLUMN IF NOT EXISTS status VARCHAR NOT NULL DEFAULT 'ready',
        ADD COLUMN IF NOT EXISTS error VARCHAR,
        ADD COLUMN IF NOT EXISTS pages_count INTEGER NOT NULL DEFAULT 0
    """,
    """
    ALTER TABLE sites
        DROP CONSTRAINT IF EXISTS sites_name_key,
        DROP CONSTRAINT IF EXISTS sites_url_key
    """,
    "DROP INDEX IF EXISTS ix_sites_name",
    "DROP INDEX IF EXISTS ix_sites_url",
    "CREATE INDEX IF NOT EXISTS ix_sites_name ON sites (name)",
    "CREATE INDEX IF NOT EXISTS ix_sites_url ON sites (url)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_sites_user_url ON sites (user_id, url)",
    "CREATE INDEX IF NOT EXISTS ix_sites_user_id ON sites (user_id)",
    """
    CREATE INDEX IF NOT EXISTS ix_messages_embedding_hnsw
        ON messages USING hnsw (embedding vector_cosine_ops)
    """,
]


def initialize_database() -> None:
    """Create the vector extension, tables, and apply schema migrations."""
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    models.Base.metadata.create_all(bind=engine)

    with engine.begin() as connection:
        for statement in SCHEMA_MIGRATIONS:
            connection.execute(text(statement))


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


for router in (
    chat_router,
    history_router,
    login_router,
    scraper_router,
    voice_router,
):
    app.include_router(router)
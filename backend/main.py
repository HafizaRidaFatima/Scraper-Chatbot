from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.database.connection import engine
from backend.database import models
from backend.routes.chat import router as chat_router
from backend.routes.history import router as history_router
from backend.routes.login import router as login_router
from backend.routes.scraper import router as scraper_router

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def initialize_database() -> None:
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    models.Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE sites "
                "ADD COLUMN IF NOT EXISTS user_id INTEGER, "
                "ADD COLUMN IF NOT EXISTS mode VARCHAR NOT NULL DEFAULT 'specific', "
                "ADD COLUMN IF NOT EXISTS status VARCHAR NOT NULL DEFAULT 'ready', "
                "ADD COLUMN IF NOT EXISTS error VARCHAR, "
                "ADD COLUMN IF NOT EXISTS pages_count INTEGER NOT NULL DEFAULT 0, "
                "ADD COLUMN IF NOT EXISTS metadata JSON NOT NULL DEFAULT '{}'"
            )
        )
        connection.execute(
            text("CREATE INDEX IF NOT EXISTS ix_sites_user_id ON sites (user_id)")
        )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(chat_router)
app.include_router(history_router)
app.include_router(login_router)
app.include_router(scraper_router)
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.config.settings import PostgreSQL_URL

engine = create_engine(
    PostgreSQL_URL,
    pool_size=5,
    pool_recycle=240,     
    pool_pre_ping=False,   
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
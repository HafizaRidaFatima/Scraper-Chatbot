from datetime import datetime
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from pgvector.sqlalchemy import Vector
from backend.database.connection import Base

class user(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

class site(Base):
    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint("user_id", "url", name="uq_sites_user_url"),
    )

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    url = Column(String, index=True)
    user_id = Column(Integer, index=True)
    mode = Column(String, nullable=False, default="specific", server_default="specific")
    status = Column(String, nullable=False, default="pending", server_default="pending")
    error = Column(String)
    pages_count = Column(Integer, nullable=False, default=0, server_default="0")
    site_metadata = Column("metadata", JSON, nullable=False, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class SitePage(Base):
    __tablename__ = "site_pages"

    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(Integer, ForeignKey("sites.id"), index=True, nullable=False)
    url = Column(String, nullable=False)
    title = Column(String)
    extraction_status = Column(String, nullable=False)
    extracted_chars = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    site_id = Column(Integer, index=True)
    content = Column(String)
    embedding = Column(Vector(384))
    created_at = Column(DateTime, default=datetime.utcnow)

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    site_id = Column(Integer, index=True)
    title = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)


class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    site_id = Column(Integer, index=True, nullable=False)
    role = Column(String, nullable=False)
    content = Column(String, nullable=False)
    sources = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ChatJob(Base):
    __tablename__ = "chat_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    site_id = Column(Integer, index=True, nullable=False)
    question = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="pending")
    answer = Column(Text)
    sources = Column(JSON, nullable=False, default=list)
    error = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
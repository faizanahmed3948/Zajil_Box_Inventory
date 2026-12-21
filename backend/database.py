"""
Database setup for BoxTrack.

Uses SQLite by default (zero-config, ships with Python). Set the DATABASE_URL
environment variable to point at Postgres/MySQL/etc. in production -
SQLAlchemy handles the rest without any code changes.
"""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()  # read backend/.env if there is one

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./boxtrack.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

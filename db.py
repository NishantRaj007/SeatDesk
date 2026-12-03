import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Load environment variables from .env
load_dotenv()

# Read database URL from environment
DATABASE_URL  = os.getenv(
    "DATABASE_URL",
    "sqlite:///./seatdesk.db"
)

# Create database engine 
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else{}
)

# Create a session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for database models
Base = declarative_base()


# Dependency to provide database sessions
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()

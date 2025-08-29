from sqlalchemy import create_engine
from typing import Generator
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
from app.core.config import Settings

SQLDATABASE_URL = Settings.SQLDATABASE_URL
print("SQL URL --> ", SQLDATABASE_URL)
print("SQL --> ", Settings.DB_HOSTNAME, Settings.DB_PORT)
engine = create_engine(SQLDATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
session = SessionLocal()
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


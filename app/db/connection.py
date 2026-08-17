import psycopg2
from psycopg2.extras import RealDictCursor
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

Base = declarative_base()

# Primary DB Engine (Admin / Schema setup / Seeding / Audit logging)
primary_engine = create_engine(
    settings.DB_URL,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True
)

SessionPrimary = sessionmaker(autocommit=False, autoflush=False, bind=primary_engine)

# Read-Only Engine (For model-generated SELECT query execution)
readonly_engine = create_engine(
    settings.DB_READONLY_URL,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True
)

SessionReadonly = sessionmaker(autocommit=False, autoflush=False, bind=readonly_engine)


def get_primary_db():
    db = SessionPrimary()
    try:
        yield db
    finally:
        db.close()


def get_readonly_db():
    db = SessionReadonly()
    try:
        yield db
    finally:
        db.close()


def execute_raw_sql_readonly(sql: str) -> list[dict]:
    """
    Executes raw SQL using a direct psycopg2 connection under app_readonly credentials.
    Returns results as a list of dicts.
    """
    conn = psycopg2.connect(settings.DB_READONLY_URL)
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql)
            if cur.description is not None:
                rows = cur.fetchall()
                return [dict(row) for row in rows]
            return []
    finally:
        conn.close()

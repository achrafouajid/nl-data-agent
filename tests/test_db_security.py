import pytest
import psycopg2
from app.core.config import settings


def test_readonly_role_prevents_insert():
    """Verify that app_readonly user gets a PermissionDenied DB error on INSERT."""
    conn = psycopg2.connect(settings.DB_READONLY_URL)
    try:
        with conn.cursor() as cur:
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cur.execute(
                    "INSERT INTO customers (name, email, plan_tier) VALUES ('Hacker', 'hacker@malicious.com', 'free');"
                )
    finally:
        conn.close()


def test_readonly_role_prevents_drop():
    """Verify that app_readonly user gets a PermissionDenied / InsufficientPrivilege DB error on DROP TABLE."""
    conn = psycopg2.connect(settings.DB_READONLY_URL)
    try:
        with conn.cursor() as cur:
            with pytest.raises(psycopg2.errors.InsufficientPrivilege):
                cur.execute("DROP TABLE tickets;")
    finally:
        conn.close()


def test_readonly_role_allows_select():
    """Verify that app_readonly user CAN execute SELECT queries cleanly."""
    conn = psycopg2.connect(settings.DB_READONLY_URL)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM customers;")
            row = cur.fetchone()
            assert row[0] >= 50
    finally:
        conn.close()

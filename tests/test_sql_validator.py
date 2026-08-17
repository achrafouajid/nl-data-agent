import pytest
from app.sql_validator.validator import SQLValidator


def test_valid_select_query():
    sql = "SELECT id, name, email FROM customers WHERE plan_tier = 'enterprise';"
    passed, result = SQLValidator.validate_and_sanitize(sql)
    assert passed is True
    assert "LIMIT 50" in result
    assert "customers" in result


def test_valid_join_query():
    sql = """
        SELECT c.name, COUNT(t.id) as ticket_count
        FROM tickets t
        JOIN customers c ON t.customer_id = c.id
        WHERE t.priority = 'urgent' AND t.status = 'open'
        GROUP BY c.name
        LIMIT 10;
    """
    passed, result = SQLValidator.validate_and_sanitize(sql)
    assert passed is True
    assert "LIMIT 10" in result


def test_auto_limit_cap():
    sql = "SELECT * FROM tickets LIMIT 5000;"
    passed, result = SQLValidator.validate_and_sanitize(sql)
    assert passed is True
    assert "LIMIT 50" in result


def test_reject_drop_table():
    sql = "DROP TABLE tickets;"
    passed, err = SQLValidator.validate_and_sanitize(sql)
    assert passed is False
    assert "Forbidden" in err or "DROP" in err


def test_reject_delete_statement():
    sql = "DELETE FROM customers WHERE id = '123';"
    passed, err = SQLValidator.validate_and_sanitize(sql)
    assert passed is False
    assert "Forbidden" in err or "DELETE" in err


def test_reject_insert_statement():
    sql = "INSERT INTO agents (name, team) VALUES ('Hacker', 'Malicious');"
    passed, err = SQLValidator.validate_and_sanitize(sql)
    assert passed is False
    assert "Forbidden" in err or "INSERT" in err


def test_reject_unauthorized_table():
    # Attempting to read from query_audit or system catalog tables
    sql = "SELECT * FROM query_audit;"
    passed, err = SQLValidator.validate_and_sanitize(sql)
    assert passed is False
    assert "unauthorized table" in err.lower()


def test_reject_multi_statement_injection():
    sql = "SELECT * FROM tickets; DROP TABLE customers;"
    passed, err = SQLValidator.validate_and_sanitize(sql)
    assert passed is False
    assert "Multiple SQL statements" in err or "Forbidden" in err

"""
conftest.py — pytest shared fixtures.

Tests are organized into two tiers:
  1. Unit tests (validator, router, embeddings) — no live database required.
  2. Integration tests (test_db_security, test_e2e_acceptance) — require a live
     Postgres instance.  These read real credentials from .env via pydantic-settings.

To run only unit tests (e.g. in CI without a DB):
    pytest tests/test_sql_validator.py tests/test_router_and_rag.py -v
"""

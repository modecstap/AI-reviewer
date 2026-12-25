"""Shared pytest fixtures (opt-in only; no autouse)."""

import logging
import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text


@pytest.fixture(scope="session")
def postgres_engine():
    """
    PostgreSQL engine with schema migrated to Alembic head.

    Requires ``AI_REVIEWER_TEST_DATABASE_URL`` (see pytest usage error when unset).
    """
    url = os.environ.get("AI_REVIEWER_TEST_DATABASE_URL", "").strip()
    if not url:
        raise pytest.UsageError("AI_REVIEWER_TEST_DATABASE_URL is not set")
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    _reenable_ai_reviewer_loggers()
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def clean_users(postgres_engine):
    """Remove all rows from ``users`` before a test."""
    with postgres_engine.connect() as connection:
        connection.execute(text("TRUNCATE TABLE users"))
        connection.commit()
    yield


def _reenable_ai_reviewer_loggers() -> None:
    """Alembic ``fileConfig`` disables existing loggers; turn ours back on."""
    for name, item in logging.root.manager.loggerDict.items():
        if name != "ai_reviewer" and not name.startswith("ai_reviewer."):
            continue
        if isinstance(item, logging.Logger):
            item.disabled = False
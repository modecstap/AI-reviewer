from dataclasses import fields
from datetime import datetime

from psycopg.errors import UniqueViolation
from sqlalchemy import (
    Boolean,
    DateTime,
    Index,
    Integer,
    Select,
    Text,
    UniqueConstraint,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from ai_reviewer.users.account import Account
from ai_reviewer.users.errors import EmailAlreadyRegistered, NameAlreadyTaken
from ai_reviewer.users.store import AccountStore, AccountTransaction


class Base(DeclarativeBase):
    """SQLAlchemy metadata root for account tables."""


class UserRow(Base):
    """``users`` table mapping."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email_key", name="users_email_key_uq"),
        UniqueConstraint("name_key", name="users_name_key_uq"),
        Index("users_confirmation_token_hash_idx", "confirmation_token_hash"),
        Index("users_reset_token_hash_idx", "reset_token_hash"),
    )

    id: Mapped[str] = mapped_column(Text(), primary_key=True)
    email: Mapped[str] = mapped_column(Text(), nullable=False)
    email_key: Mapped[str] = mapped_column(Text(), nullable=False)
    name: Mapped[str] = mapped_column(Text(), nullable=False)
    name_key: Mapped[str] = mapped_column(Text(), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text(), nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    credential_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    confirmation_token_hash: Mapped[str | None] = mapped_column(Text())
    confirmation_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )
    reset_token_hash: Mapped[str | None] = mapped_column(Text())
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
    )


_ACCOUNT_FIELD_NAMES = tuple(field.name for field in fields(Account))
_ROW_COLUMN_NAMES = tuple(UserRow.__table__.columns.keys())
if _ACCOUNT_FIELD_NAMES != _ROW_COLUMN_NAMES:
    raise RuntimeError(
        f"Account fields {_ACCOUNT_FIELD_NAMES!r} do not match "
        f"UserRow columns {_ROW_COLUMN_NAMES!r}"
    )


def _account_field_values(account: Account) -> dict[str, object]:
    """Map ``Account`` field names to stored values."""
    return {
        field.name: getattr(account, field.name) for field in fields(Account)
    }


def _account_from_row(row: UserRow) -> Account:
    return Account(
        **{field.name: getattr(row, field.name) for field in fields(Account)},
    )


def _apply_account(row: UserRow, account: Account) -> None:
    for field in fields(Account):
        setattr(row, field.name, getattr(account, field.name))


def _row_from_account(account: Account) -> UserRow:
    return UserRow(**_account_field_values(account))


def _load(session: Session, statement: Select[tuple[UserRow]]) -> Account | None:
    row = session.scalars(statement).first()
    if row is None:
        return None
    return _account_from_row(row)


def _translate_unique(exc: IntegrityError) -> EmailAlreadyRegistered | NameAlreadyTaken:
    cause = exc.orig
    if not isinstance(cause, UniqueViolation):
        raise exc
    constraint = cause.diag.constraint_name
    if constraint == "users_email_key_uq":
        return EmailAlreadyRegistered()
    if constraint == "users_name_key_uq":
        return NameAlreadyTaken()
    raise exc


class PostgresAccountTransaction:
    """SQLAlchemy session scoped to one account transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._finished = False

    def by_email_key(self, email_key: str) -> Account | None:
        """
        Load an account by case-folded email key.

        :param email_key: ``EmailAddress`` case-fold key

        :return: matching account or ``None``
        """
        stmt = select(UserRow).where(UserRow.email_key == email_key)
        return _load(self._session, stmt)

    def by_name_key(self, name_key: str) -> Account | None:
        """
        Load an account by case-folded display name key.

        :param name_key: ``DisplayName`` case-fold key

        :return: matching account or ``None``
        """
        stmt = select(UserRow).where(UserRow.name_key == name_key)
        return _load(self._session, stmt)

    def by_id(self, user_id: str) -> Account | None:
        """
        Load an account by primary key.

        :param user_id: stored user id

        :return: matching account or ``None``
        """
        stmt = select(UserRow).where(UserRow.id == user_id)
        return _load(self._session, stmt)

    def by_confirmation_token_hash(self, token_hash: str) -> Account | None:
        """
        Load an account by confirmation token digest.

        :param token_hash: SHA-256 hex of the raw token

        :return: matching account or ``None``
        """
        stmt = select(UserRow).where(
            UserRow.confirmation_token_hash == token_hash,
        )
        return _load(self._session, stmt)

    def by_reset_token_hash(self, token_hash: str) -> Account | None:
        """
        Load an account by password-reset token digest.

        :param token_hash: SHA-256 hex of the raw token

        :return: matching account or ``None``
        """
        stmt = select(UserRow).where(UserRow.reset_token_hash == token_hash)
        return _load(self._session, stmt)

    def add(self, account: Account) -> None:
        """
        Insert a new account row.

        :param account: domain account to persist
        """
        self._session.add(_row_from_account(account))

    def save(self, account: Account) -> None:
        """
        Update an existing account row.

        :param account: domain account with changed fields
        """
        row = self._session.get(UserRow, account.id)
        if row is None:
            self._session.add(_row_from_account(account))
            return
        _apply_account(row, account)

    def commit(self) -> None:
        """
        Commit the transaction.

        :raises EmailAlreadyRegistered: unique violation on email key
        :raises NameAlreadyTaken: unique violation on display name key
        """
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            self._finished = True
            raise _translate_unique(exc) from exc
        self._finished = True

    def rollback(self) -> None:
        """Roll back the transaction."""
        self._session.rollback()
        self._finished = True

    def close(self) -> None:
        """Roll back if still open, then release the session."""
        if not self._finished:
            self._session.rollback()
        self._session.close()


class PostgresAccountStore:
    """PostgreSQL implementation of ``AccountStore``."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        """
        Bind the store to a SQLAlchemy session factory.

        :param session_factory: creates one session per transaction
        """
        self._session_factory = session_factory

    def begin(self) -> AccountTransaction:
        """
        Open a new transaction.

        :return: transaction bound to one session
        """
        return PostgresAccountTransaction(self._session_factory())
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


def _account_from_row(row: UserRow) -> Account:
    return Account(
        id=row.id,
        email=row.email,
        email_key=row.email_key,
        name=row.name,
        name_key=row.name_key,
        password_hash=row.password_hash,
        confirmed=row.confirmed,
        credential_version=row.credential_version,
        confirmation_token_hash=row.confirmation_token_hash,
        confirmation_token_expires_at=row.confirmation_token_expires_at,
        reset_token_hash=row.reset_token_hash,
        reset_token_expires_at=row.reset_token_expires_at,
    )


def _apply_account(row: UserRow, account: Account) -> None:
    row.email = account.email
    row.email_key = account.email_key
    row.name = account.name
    row.name_key = account.name_key
    row.password_hash = account.password_hash
    row.confirmed = account.confirmed
    row.credential_version = account.credential_version
    row.confirmation_token_hash = account.confirmation_token_hash
    row.confirmation_token_expires_at = account.confirmation_token_expires_at
    row.reset_token_hash = account.reset_token_hash
    row.reset_token_expires_at = account.reset_token_expires_at


def _row_from_account(account: Account) -> UserRow:
    return UserRow(
        id=account.id,
        email=account.email,
        email_key=account.email_key,
        name=account.name,
        name_key=account.name_key,
        password_hash=account.password_hash,
        confirmed=account.confirmed,
        credential_version=account.credential_version,
        confirmation_token_hash=account.confirmation_token_hash,
        confirmation_token_expires_at=account.confirmation_token_expires_at,
        reset_token_hash=account.reset_token_hash,
        reset_token_expires_at=account.reset_token_expires_at,
    )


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
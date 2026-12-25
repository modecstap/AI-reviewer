from typing import Protocol

from ai_reviewer.users.account import Account


class AccountTransaction(Protocol):
    """One database transaction over account rows."""

    def by_email_key(self, email_key: str) -> Account | None:
        """
        Load an account by case-folded email key.

        :param email_key: ``EmailAddress`` case-fold key

        :return: matching account or ``None``
        """
        ...

    def by_name_key(self, name_key: str) -> Account | None:
        """
        Load an account by case-folded display name key.

        :param name_key: ``DisplayName`` case-fold key

        :return: matching account or ``None``
        """
        ...

    def by_id(self, user_id: str) -> Account | None:
        """
        Load an account by primary key.

        :param user_id: stored user id

        :return: matching account or ``None``
        """
        ...

    def by_confirmation_token_hash(self, token_hash: str) -> Account | None:
        """
        Load an account by confirmation token digest.

        :param token_hash: SHA-256 hex of the raw token

        :return: matching account or ``None``
        """
        ...

    def by_reset_token_hash(self, token_hash: str) -> Account | None:
        """
        Load an account by password-reset token digest.

        :param token_hash: SHA-256 hex of the raw token

        :return: matching account or ``None``
        """
        ...

    def add(self, account: Account) -> None:
        """
        Insert a new account row.

        :param account: domain account to persist
        """
        ...

    def save(self, account: Account) -> None:
        """
        Update an existing account row.

        :param account: domain account with changed fields
        """
        ...

    def commit(self) -> None:
        """
        Commit the transaction.

        :raises EmailAlreadyRegistered: unique violation on email key
        :raises NameAlreadyTaken: unique violation on display name key
        """

    def rollback(self) -> None:
        """Roll back the transaction."""

    def close(self) -> None:
        """Roll back if still open, then release the session."""


class AccountStore(Protocol):
    """Factory for account transactions."""

    def begin(self) -> AccountTransaction:
        """
        Open a new transaction.

        :return: transaction bound to one session
        """
        ...
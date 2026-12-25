from dataclasses import dataclass, replace
from datetime import datetime


@dataclass(frozen=True)
class Account:
    """One user row: credentials, confirmation, and reset token fields."""

    id: str
    email: str
    email_key: str
    name: str
    name_key: str
    password_hash: str
    confirmed: bool
    credential_version: int
    confirmation_token_hash: str | None
    confirmation_token_expires_at: datetime | None
    reset_token_hash: str | None
    reset_token_expires_at: datetime | None

    def with_confirmation(
        self,
        token_hash: str,
        expires_at: datetime,
    ) -> Account:
        """
        Replace the stored confirmation token and deadline.

        :param token_hash: SHA-256 hex digest
        :param expires_at: aware UTC expiry

        :return: updated account
        """
        return replace(
            self,
            confirmation_token_hash=token_hash,
            confirmation_token_expires_at=expires_at,
        )

    def with_reset(self, token_hash: str, expires_at: datetime) -> Account:
        """
        Replace the stored password-reset token and deadline.

        :param token_hash: SHA-256 hex digest
        :param expires_at: aware UTC expiry

        :return: updated account
        """
        return replace(
            self,
            reset_token_hash=token_hash,
            reset_token_expires_at=expires_at,
        )

    def confirm(self) -> Account:
        """
        Mark the account confirmed and clear confirmation token fields.

        :return: updated account
        """
        return replace(
            self,
            confirmed=True,
            confirmation_token_hash=None,
            confirmation_token_expires_at=None,
        )

    def reset_password(self, password_hash: str) -> Account:
        """
        Store a new password hash and clear reset token fields.

        :param password_hash: scrypt string from ``Password.seal``

        :return: updated account with incremented credential version
        """
        return replace(
            self,
            password_hash=password_hash,
            credential_version=self.credential_version + 1,
            reset_token_hash=None,
            reset_token_expires_at=None,
        )
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone

from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.errors import InvalidOrExpiredToken
from ai_reviewer.users.password import Password


@dataclass(frozen=True)
class ResetRequest:
    """Password-reset payload from the transport layer."""

    token: str
    password: str


class ResetPassword:
    """Apply a new password using a one-time reset token."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: ResetRequest) -> None:
        """
        Store a new password hash and invalidate older access tokens.

        :param request: raw reset token and new password

        :raises InvalidPassword: before token lookup when length is invalid
        :raises InvalidOrExpiredToken: when the token is unknown or expired
        """
        password_hash = Password.seal(request.password)
        digest = hashlib.sha256(request.token.encode()).hexdigest()
        transaction = self._deps.store.begin()
        try:
            account = transaction.by_reset_token_hash(digest)
            now = datetime.now(timezone.utc)
            if account is None:
                raise InvalidOrExpiredToken
            expires = account.reset_token_expires_at
            if expires is None or expires <= now:
                raise InvalidOrExpiredToken
            transaction.save(account.reset_password(password_hash))
            transaction.commit()
        finally:
            transaction.close()
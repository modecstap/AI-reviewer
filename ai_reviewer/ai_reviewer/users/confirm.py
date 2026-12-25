from dataclasses import dataclass
from datetime import datetime, timezone

from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.errors import InvalidOrExpiredToken
from ai_reviewer.users.tokens import AccountToken


@dataclass(frozen=True)
class ConfirmRequest:
    """Email confirmation token from the transport layer."""

    token: str


class ConfirmAccount:
    """Confirm an account using a one-time confirmation token."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: ConfirmRequest) -> None:
        """
        Mark the matching unconfirmed account as confirmed.

        :param request: raw urlsafe confirmation token

        :raises InvalidOrExpiredToken: when the token is unknown, expired,
            already used, or the account is already confirmed
        """
        digest = AccountToken.digest(request.token)
        transaction = self._deps.store.begin()
        try:
            account = transaction.by_confirmation_token_hash(digest)
            now = datetime.now(timezone.utc)
            if account is None or account.confirmed:
                raise InvalidOrExpiredToken
            if AccountToken.expired(account.confirmation_token_expires_at, now):
                raise InvalidOrExpiredToken
            transaction.save(account.confirm())
            transaction.commit()
        finally:
            transaction.close()
from dataclasses import dataclass
from datetime import datetime, timezone

from ai_reviewer.users.delivery import PendingTokenMail, TokenDelivery
from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.email_address import EmailAddress
from ai_reviewer.users.errors import InvalidEmail, MailDeliveryFailed
from ai_reviewer.users.letters import AccountLetters
from ai_reviewer.users.tokens import AccountToken


@dataclass(frozen=True)
class ResendRequest:
    """Resend-confirmation payload from the transport layer."""

    email: str


class ResendConfirmation:
    """Replace the confirmation token and send a new confirmation letter."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: ResendRequest) -> None:
        """
        Send a new confirmation link for an unconfirmed user, if any.

        :param request: email as submitted

        :raises MailDeliveryFailed: when SMTP fails after replacing the token
        """
        try:
            email = EmailAddress.parse(request.email)
        except InvalidEmail:
            return
        transaction = self._deps.store.begin()
        try:
            account = transaction.by_email_key(email.email_key)
            if account is None or account.confirmed:
                return
            raw_token, token_hash = AccountToken.generate()
            now = datetime.now(timezone.utc)
            updated = account.with_confirmation(
                token_hash,
                AccountToken.confirmation_deadline(now),
            )
            subject, body = AccountLetters.confirmation(
                self._deps.public_url,
                raw_token,
            )
            TokenDelivery(self._deps).commit(
                PendingTokenMail(
                    transaction,
                    updated,
                    subject,
                    body,
                    False,
                ),
            )
        finally:
            transaction.close()
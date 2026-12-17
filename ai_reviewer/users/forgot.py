from dataclasses import dataclass
from datetime import datetime, timezone

from ai_reviewer.users.delivery import PendingTokenMail, TokenDelivery
from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.email_address import EmailAddress
from ai_reviewer.users.errors import InvalidEmail, MailDeliveryFailed
from ai_reviewer.users.letters import AccountLetters
from ai_reviewer.users.tokens import AccountToken


@dataclass(frozen=True)
class ForgotRequest:
    """Forgot-password payload from the transport layer."""

    email: str


class ForgotPassword:
    """Issue a password-reset token for a confirmed user."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: ForgotRequest) -> None:
        """
        Send a reset token when the email belongs to a confirmed user.

        :param request: email as submitted

        :raises MailDeliveryFailed: when SMTP fails after storing the token
        """
        try:
            email = EmailAddress.parse(request.email)
        except InvalidEmail:
            return
        transaction = self._deps.store.begin()
        try:
            account = transaction.by_email_key(email.email_key)
            if account is None or not account.confirmed:
                return
            raw_token, token_hash = AccountToken.generate()
            now = datetime.now(timezone.utc)
            updated = account.with_reset(
                token_hash,
                AccountToken.reset_deadline(now),
            )
            subject, body = AccountLetters.reset(raw_token)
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
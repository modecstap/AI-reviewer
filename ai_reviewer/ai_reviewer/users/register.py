import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from ai_reviewer.users.account import Account
from ai_reviewer.users.delivery import PendingTokenMail, TokenDelivery
from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.display_name import DisplayName
from ai_reviewer.users.email_address import EmailAddress
from ai_reviewer.users.errors import (
    EmailAlreadyRegistered,
    MailDeliveryFailed,
    NameAlreadyTaken,
)
from ai_reviewer.users.letters import AccountLetters
from ai_reviewer.users.password import Password
from ai_reviewer.users.store import AccountTransaction
from ai_reviewer.users.tokens import AccountToken


@dataclass(frozen=True)
class RegisterRequest:
    """Registration payload from the transport layer."""

    email: str
    password: str
    name: str


class RegisterAccount:
    """Register an unconfirmed user and send the confirmation letter."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: RegisterRequest) -> str:
        """
        Validate input, persist an unconfirmed user, and send confirmation mail.

        :param request: email, password, and display name as submitted

        :raises InvalidEmail: when the email fails format rules
        :raises InvalidName: when the display name fails format rules
        :raises InvalidPassword: when password length is out of range
        :raises EmailAlreadyRegistered: when the email key already exists
        :raises NameAlreadyTaken: when the display name key already exists
        :raises MailDeliveryFailed: when SMTP delivery fails after insert

        :return: new user id
        """
        email = EmailAddress.parse(request.email)
        display = DisplayName.parse(request.name)
        password_hash = Password.seal(request.password)
        transaction = self._deps.store.begin()
        try:
            self._ensure_unique(transaction, email.email_key, display.name_key)
            raw_token, token_hash = AccountToken.generate()
            now = datetime.now(timezone.utc)
            account = Account(
                id=str(uuid.uuid4()),
                email=email.email,
                email_key=email.email_key,
                name=display.name,
                name_key=display.name_key,
                password_hash=password_hash,
                confirmed=False,
                credential_version=1,
                confirmation_token_hash=token_hash,
                confirmation_token_expires_at=AccountToken.confirmation_deadline(
                    now
                ),
                reset_token_hash=None,
                reset_token_expires_at=None,
            )
            subject, body = AccountLetters.confirmation(
                self._deps.public_url,
                raw_token,
            )
            TokenDelivery(self._deps).commit(
                PendingTokenMail(
                    transaction,
                    account,
                    subject,
                    body,
                    True,
                ),
            )
            return account.id
        finally:
            transaction.close()

    def _ensure_unique(
        self,
        transaction: AccountTransaction,
        email_key: str,
        name_key: str,
    ) -> None:
        """
        Reject duplicate email or display name keys.

        :param transaction: open account transaction
        :param email_key: case-folded email
        :param name_key: case-folded display name

        :raises EmailAlreadyRegistered: when the email key exists
        :raises NameAlreadyTaken: when the name key exists
        """
        if transaction.by_email_key(email_key) is not None:
            raise EmailAlreadyRegistered
        if transaction.by_name_key(name_key) is not None:
            raise NameAlreadyTaken
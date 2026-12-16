from dataclasses import dataclass

from ai_reviewer.users.deps import AccountDeps
from ai_reviewer.users.email_address import EmailAddress
from ai_reviewer.users.errors import (
    EmailNotConfirmed,
    InvalidCredentials,
    InvalidEmail,
)
from ai_reviewer.users.password import Password
from ai_reviewer.users.user import User


@dataclass(frozen=True)
class LoginRequest:
    """Login payload from the transport layer."""

    email: str
    password: str


class LoginAccount:
    """Authenticate a user and issue an access token."""

    def __init__(self, deps: AccountDeps) -> None:
        """
        Bind shared account dependencies.

        :param deps: store, mailer, public URL, and token issuer
        """
        self._deps = deps

    def execute(self, request: LoginRequest) -> str:
        """
        Verify credentials and mint an access JWT for a confirmed user.

        :param request: email and password as submitted

        :raises InvalidCredentials: when the email or password does not match
        :raises EmailNotConfirmed: when the password matches but email
            is not confirmed yet

        :return: access JWT string
        """
        try:
            email = EmailAddress.parse(request.email)
        except InvalidEmail:
            Password.burn_unknown(request.password)
            raise InvalidCredentials from None
        transaction = self._deps.store.begin()
        try:
            account = transaction.by_email_key(email.email_key)
            if account is None:
                Password.burn_unknown(request.password)
                raise InvalidCredentials
            if not Password.matches(account.password_hash, request.password):
                raise InvalidCredentials
            if not account.confirmed:
                raise EmailNotConfirmed
            user = User(id=account.id, name=account.name)
            return self._deps.access_tokens.issue(
                user,
                account.credential_version,
            )
        finally:
            transaction.close()
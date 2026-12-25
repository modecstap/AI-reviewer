from dataclasses import dataclass

from ai_reviewer.users.access_token import AccessTokens
from ai_reviewer.users.mail import AccountMail
from ai_reviewer.users.store import AccountStore


@dataclass(frozen=True)
class AccountDeps:
    """Shared dependencies for account use cases."""

    store: AccountStore
    mail: AccountMail
    public_url: str
    access_tokens: AccessTokens
from ai_reviewer.users.access_token import AccessClaims
from ai_reviewer.users.errors import AuthenticationFailed
from ai_reviewer.users.store import AccountStore
from ai_reviewer.users.user import User


class AuthenticateAccessToken:
    """Resolve a verified access token to a confirmed user row."""

    def __init__(self, store: AccountStore) -> None:
        """
        Bind account storage.

        :param store: PostgreSQL account store
        """
        self._store = store

    def load(self, claims: AccessClaims) -> User:
        """
        Load the user named by verified JWT claims.

        :param claims: subject and credential version from ``AccessTokens.read``

        :raises AuthenticationFailed: when the row is missing, unconfirmed,
            or the version does not match

        :return: stored id and display name
        """
        transaction = self._store.begin()
        try:
            account = transaction.by_id(claims.subject)
            if account is None or not account.confirmed:
                raise AuthenticationFailed
            if account.credential_version != claims.version:
                raise AuthenticationFailed
            return User(id=account.id, name=account.name)
        finally:
            transaction.close()
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

from ai_reviewer.users.user import User

_ACCESS_LIFETIME = timedelta(hours=12)
_DECODE_OPTIONS = {"require": ["exp", "sub"]}


@dataclass(frozen=True)
class AccessClaims:
    """Verified access JWT subject and credential version."""

    subject: str
    version: int


class AccessTokens:
    """Issue and verify HS256 access tokens for confirmed users."""

    def __init__(self, secret: str) -> None:
        """
        Bind a signing secret.

        :param secret: ``AI_REVIEWER_JWT_SECRET`` value
        """
        self._secret = secret

    def issue(self, user: User, credential_version: int) -> str:
        """
        Mint an access token for a confirmed user.

        :param user: stored id and display name
        :param credential_version: row credential version for ``ver``

        :return: compact JWT string
        """
        now = datetime.now(timezone.utc)
        expires = now + _ACCESS_LIFETIME
        payload = {
            "sub": user.id,
            "name": user.name,
            "ver": credential_version,
            "iat": int(now.timestamp()),
            "exp": int(expires.timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def read(self, token: str) -> AccessClaims:
        """
        Verify signature and mandatory claims.

        :param token: compact JWT string

        :raises ValueError: when the token is invalid

        :return: subject and credential version (name claim ignored)
        """
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                options=_DECODE_OPTIONS,
                leeway=0,
            )
        except jwt.exceptions.PyJWTError as error:
            raise ValueError("invalid access token") from error
        if not isinstance(payload, dict):
            raise ValueError("invalid access token payload")
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject:
            raise ValueError("invalid sub")
        version = payload.get("ver")
        if type(version) is not int or isinstance(version, bool):
            raise ValueError("invalid ver")
        return AccessClaims(subject=subject, version=version)
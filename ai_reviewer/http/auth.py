import jwt
from fastapi import HTTPException
from starlette.exceptions import WebSocketException
from starlette.requests import HTTPConnection
from starlette.websockets import WebSocket

from ai_reviewer.http.user import User

_JWT_DECODE_OPTIONS = {"verify_signature": False, "verify_exp": False}


def current_user(connection: HTTPConnection) -> User:
    """
    Resolve the caller from the ``Authorization: Bearer`` header.

    :param connection: HTTP request or WebSocket connection.

    :raises HTTPException: when authentication fails on HTTP.
    :raises WebSocketException: when authentication fails on WebSocket.

    :return: stub user from JWT claims.
    """
    try:
        token = _bearer_token(connection.headers.get("Authorization"))
        payload = _decode_payload(token)
        user = _user_from_payload(payload)
    except ValueError:
        _unauthorized(connection)
    if _unsafe_user_id(user.id):
        _unauthorized(connection)
    return user


def _bearer_token(authorization: str | None) -> str:
    """Extract the JWT string from an Authorization header value."""
    if authorization is None:
        raise ValueError("missing authorization")
    scheme, _, remainder = authorization.partition(" ")
    if scheme.lower() != "bearer" or not remainder.strip():
        raise ValueError("not bearer")
    return remainder.strip()


def _decode_payload(token: str) -> dict:
    """Decode a JWT without signature or expiry checks."""
    try:
        payload = jwt.decode(token, options=_JWT_DECODE_OPTIONS)
    except jwt.exceptions.PyJWTError as error:
        raise ValueError("invalid jwt") from error
    if not isinstance(payload, dict):
        raise ValueError("invalid jwt payload")
    return payload


def _user_from_payload(payload: dict) -> User:
    """Build a user from JWT claims ``sub`` and optional ``name``."""
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ValueError("invalid sub")
    name = payload.get("name")
    display_name = name if isinstance(name, str) else ""
    return User(id=subject, name=display_name)


def _unsafe_user_id(user_id: str) -> bool:
    """Return whether ``user_id`` must not be used as a path segment."""
    if user_id in (".", ".."):
        return True
    return any(character in user_id for character in ("/", "\\", "\0"))


def _unauthorized(connection: HTTPConnection) -> None:
    """Raise the transport-appropriate authentication failure."""
    if isinstance(connection, WebSocket):
        raise WebSocketException(code=4401, reason="unauthorized")
    raise HTTPException(status_code=401, detail="Unauthorized")
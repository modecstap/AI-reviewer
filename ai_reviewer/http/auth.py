from fastapi import HTTPException
from starlette.exceptions import WebSocketException
from starlette.requests import HTTPConnection
from starlette.websockets import WebSocket

from ai_reviewer.users import AuthenticationFailed, User


def current_user(connection: HTTPConnection) -> User:
    """
    Resolve the caller from a verified ``Authorization: Bearer`` JWT.

    :param connection: HTTP request or WebSocket connection

    :raises HTTPException: when authentication fails on HTTP
    :raises WebSocketException: when authentication fails on WebSocket

    :return: confirmed user from the database after JWT verification
    """
    try:
        token = _bearer_token(connection.headers.get("Authorization"))
        claims = connection.app.state.access_tokens.read(token)
        if _unsafe_user_id(claims.subject):
            _unauthorized(connection)
        user = connection.app.state.authenticate.load(claims)
    except (ValueError, AuthenticationFailed):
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
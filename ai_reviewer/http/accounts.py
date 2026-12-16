"""HTTP routes for account registration, login, and password reset."""

from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel, ConfigDict

from fastapi import HTTPException, Response
from starlette.responses import JSONResponse

from ai_reviewer.users import AccountApi
from ai_reviewer.users.confirm import ConfirmRequest
from ai_reviewer.users.errors import (
    AccountError,
    EmailAlreadyRegistered,
    EmailNotConfirmed,
    InvalidCredentials,
    InvalidEmail,
    InvalidName,
    InvalidOrExpiredToken,
    InvalidPassword,
    MailDeliveryFailed,
    NameAlreadyTaken,
)
from ai_reviewer.users.forgot import ForgotRequest
from ai_reviewer.users.login import LoginRequest
from ai_reviewer.users.register import RegisterRequest
from ai_reviewer.users.resend import ResendRequest
from ai_reviewer.users.reset import ResetRequest

_T = TypeVar("_T")


class _RegisterBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str
    password: str
    name: str


class _LoginBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str
    password: str


class _TokenBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    token: str


class _ResetBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    token: str
    password: str


class _EmailBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str


class AuthRoutes:
    """FastAPI handlers for ``/auth/*`` account endpoints."""

    def __init__(self, accounts: AccountApi) -> None:
        """
        Wire auth routes to the in-process account API.

        :param accounts: account use cases and token verification
        """
        self._accounts = accounts

    def register(self, body: _RegisterBody) -> JSONResponse:
        """
        Create an unconfirmed user and send a confirmation letter.

        :param body: email, password, and display name

        :return: ``201`` with the new user id
        """
        request = RegisterRequest(
            email=body.email,
            password=body.password,
            name=body.name,
        )
        user_id = self._call(lambda: self._accounts.register.execute(request))
        return JSONResponse({"id": user_id}, status_code=201)

    def login(self, body: _LoginBody) -> JSONResponse:
        """
        Issue an access JWT for a confirmed user.

        :param body: email and password

        :return: ``200`` with the access token
        """
        request = LoginRequest(email=body.email, password=body.password)
        token = self._call(lambda: self._accounts.login.execute(request))
        return JSONResponse({"token": token})

    def confirm_get(self, token: str) -> Response:
        """
        Confirm an account via query-string token.

        :param token: raw confirmation token

        :return: empty ``204`` response
        """
        self._confirm(token)
        return Response(status_code=204)

    def confirm_post(self, body: _TokenBody) -> Response:
        """
        Confirm an account via JSON body token.

        :param body: raw confirmation token

        :return: empty ``204`` response
        """
        self._confirm(body.token)
        return Response(status_code=204)

    def resend_confirmation(self, body: _EmailBody) -> Response:
        """
        Replace the confirmation token and resend the letter.

        :param body: account email address

        :return: empty ``200`` response
        """
        request = ResendRequest(email=body.email)
        self._call(lambda: self._accounts.resend.execute(request))
        return Response(status_code=200)

    def forgot_password(self, body: _EmailBody) -> Response:
        """
        Send a password-reset letter when the account is confirmed.

        :param body: account email address

        :return: empty ``200`` response
        """
        request = ForgotRequest(email=body.email)
        self._call(lambda: self._accounts.forgot.execute(request))
        return Response(status_code=200)

    def reset_password(self, body: _ResetBody) -> Response:
        """
        Set a new password using a reset token.

        :param body: reset token and new password

        :return: empty ``204`` response
        """
        request = ResetRequest(token=body.token, password=body.password)
        self._call(lambda: self._accounts.reset.execute(request))
        return Response(status_code=204)

    def _confirm(self, token: str) -> None:
        request = ConfirmRequest(token=token)
        self._call(lambda: self._accounts.confirm.execute(request))

    def _call(self, action: Callable[[], _T]) -> _T:
        """
        Run an account action and map domain errors to HTTP responses.

        :param action: zero-argument callable that runs the use case

        :raises HTTPException: when a mapped ``AccountError`` is raised

        :return: use-case result
        """
        try:
            return action()
        except AccountError as error:
            _raise_http(error)


def _raise_http(error: AccountError) -> None:
    """
    Translate an account error into an ``HTTPException``.

    :param error: domain failure from an account use case

    :raises HTTPException: always
    """
    if isinstance(error, InvalidEmail):
        raise HTTPException(status_code=400, detail="Invalid email")
    if isinstance(error, InvalidName):
        raise HTTPException(status_code=400, detail="Invalid name")
    if isinstance(error, InvalidPassword):
        raise HTTPException(status_code=400, detail="Invalid password")
    if isinstance(error, EmailAlreadyRegistered):
        raise HTTPException(status_code=409, detail="Email already registered")
    if isinstance(error, NameAlreadyTaken):
        raise HTTPException(status_code=409, detail="Name already taken")
    if isinstance(error, InvalidCredentials):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if isinstance(error, EmailNotConfirmed):
        raise HTTPException(status_code=403, detail="Email not confirmed")
    if isinstance(error, InvalidOrExpiredToken):
        raise HTTPException(status_code=400, detail="Invalid or expired token")
    if isinstance(error, MailDeliveryFailed):
        raise HTTPException(status_code=503, detail="Failed to send email")
    raise error
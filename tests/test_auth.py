"""HTTP account routes, startup guard, and review JWT auth."""

import base64
import json
import os
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import MagicMock, patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from starlette.websockets import WebSocketDisconnect

from ai_reviewer.cmd.http import HttpReviewCommandLine
from ai_reviewer.http import ReviewApp
from ai_reviewer.http.settings import HttpEnvironment
from ai_reviewer.users import MailDeliveryFailed
from ai_reviewer.users.letters import AccountLetters

from tests.test_http import (
    TEST_ARTICLE,
    RecordedMail,
    build_accounts,
    confirmation_token,
    make_client,
    numeric_run_dirs,
    patch_review_run,
    post_article,
    register_confirmed_user,
    setup_catalog,
    wait_for_run_dir_count,
)

pytestmark = pytest.mark.usefixtures("clean_users")

_TEST_PASSWORD = "password123"
_PUBLIC_URL = "http://127.0.0.1:8000"
_JWT_SECRET = "test"

_REQUIRED_ENV_NAMES = (
    "AI_REVIEWER_DATABASE_URL",
    "AI_REVIEWER_JWT_SECRET",
    "AI_REVIEWER_PUBLIC_URL",
    "AI_REVIEWER_SMTP_HOST",
    "AI_REVIEWER_SMTP_PORT",
    "AI_REVIEWER_SMTP_USERNAME",
    "AI_REVIEWER_SMTP_PASSWORD",
    "AI_REVIEWER_SMTP_FROM",
)

_USER_COLUMNS = frozenset(
    {
        "id",
        "email",
        "email_key",
        "name",
        "name_key",
        "password_hash",
        "confirmed",
        "credential_version",
        "confirmation_token_hash",
        "confirmation_token_expires_at",
        "reset_token_hash",
        "reset_token_expires_at",
    }
)


@dataclass
class AuthClient:
    """Test HTTP client with mail fake and output root."""

    client: TestClient
    mail: RecordedMail
    output_root: Path


def reset_token(body: str) -> str:
    """Parse the raw reset token from the letter body."""
    lines = body.split("\n")
    assert len(lines) >= 2
    return lines[1]


def full_http_env(database_url: str) -> dict[str, str]:
    """Minimal valid HTTP process environment."""
    return {
        "AI_REVIEWER_DATABASE_URL": database_url,
        "AI_REVIEWER_JWT_SECRET": _JWT_SECRET,
        "AI_REVIEWER_PUBLIC_URL": _PUBLIC_URL,
        "AI_REVIEWER_SMTP_HOST": "localhost",
        "AI_REVIEWER_SMTP_PORT": "587",
        "AI_REVIEWER_SMTP_USERNAME": "user",
        "AI_REVIEWER_SMTP_PASSWORD": "secret",
        "AI_REVIEWER_SMTP_FROM": "noreply@test.example",
    }


def make_auth_client(tmp_path: Path, mail: RecordedMail | None = None) -> AuthClient:
    """Build a review app wired to the test database."""
    recorded = mail or RecordedMail()
    accounts, _ = build_accounts(recorded)
    output_root = tmp_path / "out"
    client = TestClient(ReviewApp(output_root, accounts).app)
    return AuthClient(client=client, mail=recorded, output_root=output_root)


def users_count(postgres_engine) -> int:
    with postgres_engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM users")).scalar_one()


def register_payload(
    email: str = "user@test.example",
    password: str = _TEST_PASSWORD,
    name: str = "User",
) -> dict[str, str]:
    return {"email": email, "password": password, "name": name}


def long_valid_email() -> str:
    local = "a" * 64
    domain_suffix = ".c.example"
    domain_body = "b" * (254 - len(local) - 1 - len(domain_suffix))
    return f"{local}@{domain_body}{domain_suffix}"


def apply_env(monkeypatch, mapping: dict[str, str]) -> None:
    for name in _REQUIRED_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    for name, value in mapping.items():
        monkeypatch.setenv(name, value)


@pytest.mark.parametrize("name", _REQUIRED_ENV_NAMES)
def test_http_startup_missing_required_var(name, monkeypatch, capsys):
    base = full_http_env("postgresql+psycopg://example")
    del base[name]
    apply_env(monkeypatch, base)
    with patch("ai_reviewer.cmd.http.uvicorn.run") as run_server:
        code = HttpReviewCommandLine().run([])
    assert code == 1
    assert f"error: missing {name}" in capsys.readouterr().err
    run_server.assert_not_called()


@pytest.mark.parametrize("name", _REQUIRED_ENV_NAMES)
def test_http_startup_blank_required_var(name, monkeypatch, capsys):
    base = full_http_env("postgresql+psycopg://example")
    base[name] = "   "
    apply_env(monkeypatch, base)
    with patch("ai_reviewer.cmd.http.uvicorn.run") as run_server:
        code = HttpReviewCommandLine().run([])
    assert code == 1
    assert f"error: missing {name}" in capsys.readouterr().err
    run_server.assert_not_called()


@pytest.mark.parametrize("port_text", ("0", "65536", "abc"))
def test_http_startup_invalid_smtp_port(port_text, monkeypatch, capsys):
    base = full_http_env("postgresql+psycopg://example")
    base["AI_REVIEWER_SMTP_PORT"] = port_text
    apply_env(monkeypatch, base)
    with patch("ai_reviewer.cmd.http.uvicorn.run") as run_server:
        code = HttpReviewCommandLine().run([])
    assert code == 1
    assert "error: invalid AI_REVIEWER_SMTP_PORT" in capsys.readouterr().err
    run_server.assert_not_called()


def test_public_url_stored_without_trailing_slash():
    mapping = full_http_env("postgresql+psycopg://example")
    mapping["AI_REVIEWER_PUBLIC_URL"] = f"{_PUBLIC_URL}/"
    environment = HttpEnvironment.from_mapping(mapping)
    assert environment.public_url == _PUBLIC_URL


def test_http_startup_success_calls_uvicorn(monkeypatch, postgres_engine):
    url = os.environ["AI_REVIEWER_TEST_DATABASE_URL"].strip()
    apply_env(monkeypatch, full_http_env(url))
    with patch("ai_reviewer.cmd.http.uvicorn.run") as run_server:
        code = HttpReviewCommandLine().run([])
    assert code == 0
    run_server.assert_called_once()


def test_users_table_columns(postgres_engine):
    with postgres_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'users'"
            )
        ).fetchall()
    names = {row[0] for row in rows}
    assert _USER_COLUMNS <= names


def test_login_never_calls_create_all(tmp_path, monkeypatch):
    auth = make_auth_client(tmp_path)
    create_all = MagicMock(side_effect=AssertionError("create_all must not run"))
    monkeypatch.setattr(
        "ai_reviewer.users.postgres.Base.metadata.create_all",
        create_all,
    )
    response = auth.client.post(
        "/auth/login",
        json={"email": "nobody@test.example", "password": _TEST_PASSWORD},
    )
    assert response.status_code == 401
    create_all.assert_not_called()


def test_register_happy_path(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "Alex@Mail.ru"
    response = auth.client.post(
        "/auth/register",
        json=register_payload(email=email, name="Alex"),
    )
    assert response.status_code == 201
    user_id = response.json()["id"]
    uuid.UUID(user_id)

    login = auth.client.post(
        "/auth/login",
        json={"email": email, "password": _TEST_PASSWORD},
    )
    assert login.status_code == 403
    assert login.json() == {"detail": "Email not confirmed"}

    assert len(auth.mail.letters) == 1
    recipient, subject, body = auth.mail.letters[0]
    assert recipient == email
    raw_token = confirmation_token(body)
    expected_subject, expected_body = AccountLetters.confirmation(
        _PUBLIC_URL,
        raw_token,
    )
    assert subject == expected_subject
    assert body == expected_body


def test_register_smtp_failure_then_retry(tmp_path, postgres_engine):
    mail = RecordedMail(fail=True)
    auth = make_auth_client(tmp_path, mail)
    payload = register_payload()
    response = auth.client.post("/auth/register", json=payload)
    assert response.status_code == 503
    assert response.json() == {"detail": "Failed to send email"}
    assert users_count(postgres_engine) == 0

    mail.fail = False
    response = auth.client.post("/auth/register", json=payload)
    assert response.status_code == 201


def test_register_duplicate_email_casefold(tmp_path):
    auth = make_auth_client(tmp_path)
    first = auth.client.post(
        "/auth/register",
        json=register_payload(email="one@test.example", name="First"),
    )
    assert first.status_code == 201
    second = auth.client.post(
        "/auth/register",
        json=register_payload(email="ONE@test.example", name="Second"),
    )
    assert second.status_code == 409
    assert second.json() == {"detail": "Email already registered"}


def test_register_duplicate_name_casefold(tmp_path):
    auth = make_auth_client(tmp_path)
    first = auth.client.post(
        "/auth/register",
        json=register_payload(email="a@test.example", name="Alice"),
    )
    assert first.status_code == 201
    second = auth.client.post(
        "/auth/register",
        json=register_payload(email="b@test.example", name="alice"),
    )
    assert second.status_code == 409
    assert second.json() == {"detail": "Name already taken"}


def test_register_email_collision_beats_name(tmp_path):
    auth = make_auth_client(tmp_path)
    assert (
        auth.client.post(
            "/auth/register",
            json=register_payload(email="owner@test.example", name="Owner"),
        ).status_code
        == 201
    )
    assert (
        auth.client.post(
            "/auth/register",
            json=register_payload(email="other@test.example", name="Bob"),
        ).status_code
        == 201
    )
    clash = auth.client.post(
        "/auth/register",
        json=register_payload(email="OWNER@test.example", name="Bob"),
    )
    assert clash.status_code == 409
    assert clash.json() == {"detail": "Email already registered"}


@pytest.mark.parametrize(
    ("payload", "detail"),
    [
        ({"email": "bad", "password": _TEST_PASSWORD, "name": "x"}, "Invalid email"),
        ({"email": "a@b.c", "password": "x", "name": "   "}, "Invalid name"),
        (
            {"email": "a@b.c", "password": _TEST_PASSWORD, "name": "x" * 65},
            "Invalid name",
        ),
        (
            {"email": "a@b.c", "password": _TEST_PASSWORD, "name": "a\nb"},
            "Invalid name",
        ),
        (
            {"email": "a@b.c", "password": "1234567", "name": "x"},
            "Invalid password",
        ),
        (
            {"email": "a@b.c", "password": "x" * 257, "name": "x"},
            "Invalid password",
        ),
        (
            {"email": " x@b.c", "password": _TEST_PASSWORD, "name": "x"},
            "Invalid email",
        ),
        (
            {
                "email": "not-an-email",
                "password": "short",
                "name": "   ",
            },
            "Invalid email",
        ),
    ],
)
def test_register_validation_errors(tmp_path, payload, detail):
    auth = make_auth_client(tmp_path)
    response = auth.client.post("/auth/register", json=payload)
    assert response.status_code == 400
    assert response.json() == {"detail": detail}


@pytest.mark.parametrize("password", ("12345678", "x" * 256))
def test_register_password_boundaries_ok(tmp_path, password):
    auth = make_auth_client(tmp_path)
    email = f"{password[:4]}@bound.example"
    response = auth.client.post(
        "/auth/register",
        json={"email": email, "password": password, "name": "n"},
    )
    assert response.status_code == 201


@pytest.mark.parametrize("name", ("A", "n" * 64))
def test_register_name_boundaries_ok(tmp_path, name):
    auth = make_auth_client(tmp_path)
    response = auth.client.post(
        "/auth/register",
        json=register_payload(
            email=f"{name.lower()}@bound.example",
            name=name,
        ),
    )
    assert response.status_code == 201


def test_register_long_email_ok(tmp_path):
    auth = make_auth_client(tmp_path)
    email = long_valid_email()
    assert len(email) == 254
    response = auth.client.post(
        "/auth/register",
        json=register_payload(email=email, name="Long"),
    )
    assert response.status_code == 201


def test_name_trimmed_and_casefold_unique(tmp_path):
    auth = make_auth_client(tmp_path)
    first = auth.client.post(
        "/auth/register",
        json=register_payload(email="t1@test.example", name=" Alice "),
    )
    assert first.status_code == 201
    login_before = auth.client.post(
        "/auth/login",
        json={"email": "t1@test.example", "password": _TEST_PASSWORD},
    )
    assert login_before.status_code == 403

    second = auth.client.post(
        "/auth/register",
        json=register_payload(email="t2@test.example", name="alice"),
    )
    assert second.status_code == 409
    assert second.json() == {"detail": "Name already taken"}

    token = confirmation_token(auth.mail.letters[0][2])
    assert auth.client.get(f"/auth/confirm?token={token}").status_code == 204
    login = auth.client.post(
        "/auth/login",
        json={"email": "t1@test.example", "password": _TEST_PASSWORD},
    )
    assert login.status_code == 200
    claims = jwt.decode(
        login.json()["token"],
        _JWT_SECRET,
        algorithms=["HS256"],
    )
    assert claims["name"] == "Alice"


def test_register_ann_marie_ok(tmp_path):
    auth = make_auth_client(tmp_path)
    response = auth.client.post(
        "/auth/register",
        json=register_payload(email="ann@test.example", name="Ann Marie"),
    )
    assert response.status_code == 201


@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("ghost@test.example", _TEST_PASSWORD),
        ("ghost@test.example", "wrong-password"),
        ("not-an-email", _TEST_PASSWORD),
    ],
)
def test_login_invalid_credentials(tmp_path, email, password):
    auth = make_auth_client(tmp_path)
    auth.client.post(
        "/auth/register",
        json=register_payload(email="real@test.example", name="Real"),
    )
    response = auth.client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}
    assert "token" not in response.json()


def test_login_wrong_password_registered_user(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "pwd@test.example"
    auth.client.post("/auth/register", json=register_payload(email=email, name="Pwd"))
    response = auth.client.post(
        "/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}


def test_login_unconfirmed_forbidden(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "wait@test.example"
    auth.client.post("/auth/register", json=register_payload(email=email, name="Wait"))
    response = auth.client.post(
        "/auth/login",
        json={"email": email, "password": _TEST_PASSWORD},
    )
    assert response.status_code == 403
    assert response.json() == {"detail": "Email not confirmed"}
    assert "token" not in response.json()


def test_login_after_confirm_jwt_shape(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "jwt@test.example"
    reg = auth.client.post(
        "/auth/register",
        json=register_payload(email=email, name="Jwt User"),
    )
    user_id = reg.json()["id"]
    token = confirmation_token(auth.mail.letters[0][2])
    assert auth.client.get(f"/auth/confirm?token={token}").status_code == 204

    login = auth.client.post(
        "/auth/login",
        json={"email": email, "password": _TEST_PASSWORD},
    )
    assert login.status_code == 200
    access = login.json()["token"]
    header = jwt.get_unverified_header(access)
    claims = jwt.decode(access, _JWT_SECRET, algorithms=["HS256"])
    assert header["alg"] == "HS256"
    assert claims["sub"] == user_id
    assert claims["name"] == "Jwt User"
    assert "iss" not in claims
    assert "aud" not in claims
    expected_exp = int(time.time()) + 12 * 3600
    assert abs(claims["exp"] - expected_exp) <= 120


def test_confirm_get_and_post(tmp_path):
    auth = make_auth_client(tmp_path)

    def fresh_token(alias: str) -> str:
        email = f"{alias}@test.example"
        auth.client.post(
            "/auth/register",
            json=register_payload(email=email, name=alias),
        )
        return confirmation_token(auth.mail.letters[-1][2])

    get_token = fresh_token("getuser")
    assert auth.client.get(f"/auth/confirm?token={get_token}").status_code == 204
    post_token = fresh_token("postuser")
    assert (
        auth.client.post("/auth/confirm", json={"token": post_token}).status_code
        == 204
    )
    login = auth.client.post(
        "/auth/login",
        json={"email": "postuser@test.example", "password": _TEST_PASSWORD},
    )
    assert login.status_code == 200


@pytest.mark.parametrize("token", ("", "not-a-real-token"))
def test_confirm_rejects_bad_tokens(tmp_path, token):
    auth = make_auth_client(tmp_path)
    response = auth.client.get(f"/auth/confirm?token={token}")
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid or expired token"}


def test_confirm_rejects_reuse(tmp_path):
    auth = make_auth_client(tmp_path)
    auth.client.post("/auth/register", json=register_payload())
    token = confirmation_token(auth.mail.letters[0][2])
    assert auth.client.get(f"/auth/confirm?token={token}").status_code == 204
    again = auth.client.get(f"/auth/confirm?token={token}")
    assert again.status_code == 400
    assert again.json() == {"detail": "Invalid or expired token"}


def test_confirm_rejects_expired_hash(tmp_path, postgres_engine):
    auth = make_auth_client(tmp_path)
    auth.client.post("/auth/register", json=register_payload())
    token = confirmation_token(auth.mail.letters[0][2])
    with postgres_engine.connect() as connection:
        connection.execute(
            text(
                "UPDATE users SET confirmation_token_expires_at = "
                "NOW() - INTERVAL '1 minute'"
            )
        )
        connection.commit()
    response = auth.client.get(f"/auth/confirm?token={token}")
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid or expired token"}


def test_resend_invalidates_old_confirmation_token(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "resend@test.example"
    auth.client.post("/auth/register", json=register_payload(email=email, name="Rs"))
    old_token = confirmation_token(auth.mail.letters[0][2])
    assert (
        auth.client.post(
            "/auth/resend-confirmation",
            json={"email": email},
        ).status_code
        == 200
    )
    new_token = confirmation_token(auth.mail.letters[-1][2])
    assert old_token != new_token
    assert auth.client.get(f"/auth/confirm?token={old_token}").status_code == 400
    assert auth.client.get(f"/auth/confirm?token={new_token}").status_code == 204


def test_resend_smtp_failure_keeps_old_token(tmp_path):
    mail = RecordedMail()
    auth = make_auth_client(tmp_path, mail)
    email = "rsfail@test.example"
    auth.client.post("/auth/register", json=register_payload(email=email, name="R"))
    old_token = confirmation_token(mail.letters[0][2])
    mail.fail = True
    response = auth.client.post(
        "/auth/resend-confirmation",
        json={"email": email},
    )
    assert response.status_code == 503
    mail.fail = False
    assert auth.client.get(f"/auth/confirm?token={old_token}").status_code == 204


@pytest.mark.parametrize(
    "route",
    ("/auth/resend-confirmation", "/auth/forgot-password"),
)
def test_resend_and_forgot_unknown_email_ok(tmp_path, route):
    auth = make_auth_client(tmp_path)
    response = auth.client.post(route, json={"email": "nobody@test.example"})
    assert response.status_code == 200
    assert response.content == b""
    assert auth.mail.letters == []


def test_resend_confirmed_user_silent(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "done@test.example"
    register_confirmed_user(auth.client, auth.mail, "done", name="Done")
    letters_before = len(auth.mail.letters)
    response = auth.client.post(
        "/auth/resend-confirmation",
        json={"email": email},
    )
    assert response.status_code == 200
    assert len(auth.mail.letters) == letters_before


def test_forgot_unconfirmed_silent(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "new@test.example"
    auth.client.post("/auth/register", json=register_payload(email=email, name="N"))
    response = auth.client.post("/auth/forgot-password", json={"email": email})
    assert response.status_code == 200
    assert len(auth.mail.letters) == 1


def test_forgot_confirmed_sends_reset_letter(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "reset@test.example"
    register_confirmed_user(auth.client, auth.mail, "reset", name="Reset")
    letters_before = len(auth.mail.letters)
    response = auth.client.post("/auth/forgot-password", json={"email": email})
    assert response.status_code == 200
    assert len(auth.mail.letters) == letters_before + 1
    _, subject, body = auth.mail.letters[-1]
    raw = reset_token(body)
    expected_subject, expected_body = AccountLetters.reset(raw)
    assert subject == expected_subject
    assert body == expected_body


def test_forgot_smtp_failure_keeps_prior_reset_token(tmp_path):
    mail = RecordedMail()
    auth = make_auth_client(tmp_path, mail)
    email = "fgfail@test.example"
    response = auth.client.post(
        "/auth/register",
        json=register_payload(email=email, name="Fg"),
    )
    assert response.status_code == 201
    confirm_tok = confirmation_token(mail.letters[0][2])
    assert auth.client.get(f"/auth/confirm?token={confirm_tok}").status_code == 204
    assert (
        auth.client.post("/auth/forgot-password", json={"email": email}).status_code
        == 200
    )
    prior_reset = reset_token(mail.letters[-1][2])
    mail.fail = True
    assert (
        auth.client.post("/auth/forgot-password", json={"email": email}).status_code
        == 503
    )
    mail.fail = False
    new_password = "newpass99"
    assert (
        auth.client.post(
            "/auth/reset-password",
            json={"token": prior_reset, "password": new_password},
        ).status_code
        == 204
    )


def test_reset_happy_path_and_login(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "chg@test.example"
    register_confirmed_user(auth.client, auth.mail, "chg", name="Chg")
    auth.client.post("/auth/forgot-password", json={"email": email})
    token = reset_token(auth.mail.letters[-1][2])
    new_password = "brandnew9"
    assert (
        auth.client.post(
            "/auth/reset-password",
            json={"token": token, "password": new_password},
        ).status_code
        == 204
    )
    old_login = auth.client.post(
        "/auth/login",
        json={"email": email, "password": _TEST_PASSWORD},
    )
    assert old_login.status_code == 401
    new_login = auth.client.post(
        "/auth/login",
        json={"email": email, "password": new_password},
    )
    assert new_login.status_code == 200


def test_reset_short_password_does_not_burn_token(tmp_path):
    auth = make_auth_client(tmp_path)
    email = "keep@test.example"
    register_confirmed_user(auth.client, auth.mail, "keep", name="Keep")
    auth.client.post("/auth/forgot-password", json={"email": email})
    token = reset_token(auth.mail.letters[-1][2])
    bad = auth.client.post(
        "/auth/reset-password",
        json={"token": token, "password": "1234567"},
    )
    assert bad.status_code == 400
    assert bad.json() == {"detail": "Invalid password"}
    good = auth.client.post(
        "/auth/reset-password",
        json={"token": token, "password": "goodpass1"},
    )
    assert good.status_code == 204


@pytest.mark.parametrize(
    "setup",
    ("unknown", "expired", "reused"),
)
def test_reset_rejects_bad_tokens(tmp_path, postgres_engine, setup):
    auth = make_auth_client(tmp_path)
    email = f"{setup}@test.example"
    register_confirmed_user(auth.client, auth.mail, setup, name="X")
    auth.client.post("/auth/forgot-password", json={"email": email})
    token = reset_token(auth.mail.letters[-1][2])
    if setup == "unknown":
        token = "not-the-token"
    elif setup == "expired":
        with postgres_engine.connect() as connection:
            connection.execute(
                text(
                    "UPDATE users SET reset_token_expires_at = "
                    "NOW() - INTERVAL '1 minute'"
                )
            )
            connection.commit()
    else:
        assert (
            auth.client.post(
                "/auth/reset-password",
                json={"token": token, "password": "another99"},
            ).status_code
            == 204
        )
    response = auth.client.post(
        "/auth/reset-password",
        json={"token": token, "password": "another99"},
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid or expired token"}


def _article_upload():
    return {
        "article": (
            "article.docx",
            TEST_ARTICLE.read_bytes(),
            "application/octet-stream",
        )
    }


def _unauthorized_review_post(client, output_root, user_id, headers):
    before = len(numeric_run_dirs(output_root, user_id))
    response = client.post("/reviews", headers=headers, files=_article_upload())
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}
    assert len(numeric_run_dirs(output_root, user_id)) == before


def _unauthorized_review_ws(client, headers):
    review_id = str(uuid.uuid4())
    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=headers,
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4401


def test_review_auth_owner_run_dir(
    tmp_path, monkeypatch, postgres_engine,
):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    review_id = post_article(client, auth.header("alice"))
    assert review_id
    assert wait_for_run_dir_count(output_root, user_id, 1)


def test_review_auth_other_user_404(
    tmp_path, monkeypatch, postgres_engine,
):
    client, _output_root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        user_aliases=("alice", "bob"),
    )
    review_id = post_article(client, auth.header("alice"))
    response = client.get(
        f"/reviews/{review_id}/files/report.json",
        headers=auth.header("bob"),
    )
    assert response.status_code == 404
    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=auth.header("bob"),
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4404


@pytest.mark.parametrize(
    "headers",
    (
        None,
        {"Authorization": "Bearer not-a-jwt"},
    ),
)
def test_review_auth_rejects_bad_bearer(
    tmp_path, monkeypatch, postgres_engine, headers,
):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    if headers is None:
        response = client.post("/reviews", files=_article_upload())
        assert response.status_code == 401
        assert len(numeric_run_dirs(output_root, user_id)) == 0
    else:
        _unauthorized_review_post(client, output_root, user_id, headers)
        _unauthorized_review_ws(client, headers)


def test_review_auth_rejects_alg_none(tmp_path, monkeypatch, postgres_engine):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "none", "typ": "JWT"}).encode()
    ).decode().rstrip("=")
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": user_id, "exp": int(time.time()) + 3600}).encode()
    ).decode().rstrip("=")
    token = f"{header}.{payload}."
    headers = {"Authorization": f"Bearer {token}"}
    _unauthorized_review_post(client, output_root, user_id, headers)
    _unauthorized_review_ws(client, headers)


def test_review_auth_rejects_wrong_secret_and_expired(
    tmp_path, monkeypatch, postgres_engine,
):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    now = int(time.time())
    for token in (
        jwt.encode(
            {"sub": user_id, "name": "alice", "ver": 1, "iat": now, "exp": now + 60},
            "wrong",
            algorithm="HS256",
        ),
        jwt.encode(
            {"sub": user_id, "name": "alice", "ver": 1, "iat": now - 7200,
             "exp": now - 3600},
            _JWT_SECRET,
            algorithm="HS256",
        ),
    ):
        headers = {"Authorization": f"Bearer {token}"}
        _unauthorized_review_post(client, output_root, user_id, headers)
        _unauthorized_review_ws(client, headers)


def test_review_auth_rejects_unconfirmed_sub(tmp_path, monkeypatch, postgres_engine):
    client, output_root, _auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        user_aliases=(),
    )
    accounts, mail = build_accounts()
    bare = TestClient(ReviewApp(output_root, accounts).app)
    email = "raw@test.example"
    reg = bare.post(
        "/auth/register",
        json=register_payload(email=email, name="Raw"),
    )
    user_id = reg.json()["id"]
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": user_id,
            "name": "Raw",
            "ver": 1,
            "iat": now,
            "exp": now + 3600,
        },
        _JWT_SECRET,
        algorithm="HS256",
    )
    headers = {"Authorization": f"Bearer {token}"}
    _unauthorized_review_post(bare, output_root, user_id, headers)
    _unauthorized_review_ws(bare, headers)


def test_review_auth_rejects_unsafe_sub(tmp_path, monkeypatch, postgres_engine):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": "../x",
            "name": "x",
            "ver": 1,
            "iat": now,
            "exp": now + 3600,
        },
        _JWT_SECRET,
        algorithm="HS256",
    )
    headers = {"Authorization": f"Bearer {token}"}
    _unauthorized_review_post(client, output_root, user_id, headers)
    _unauthorized_review_ws(client, headers)


def test_review_auth_ignores_wrong_name_claim(
    tmp_path, monkeypatch, postgres_engine,
):
    client, output_root, auth = make_client(
        tmp_path, monkeypatch, postgres_engine, "solo",
    )
    user_id = auth.user_id("alice")
    token = auth.tokens["alice"]
    claims = jwt.decode(token, _JWT_SECRET, algorithms=["HS256"])
    claims["name"] = "not-the-real-name"
    bad_name = jwt.encode(claims, _JWT_SECRET, algorithm="HS256")
    headers = {"Authorization": f"Bearer {bad_name}"}
    review_id = post_article(client, headers)
    assert review_id
    assert wait_for_run_dir_count(output_root, user_id, 1)


def test_review_auth_old_jwt_invalid_after_reset(
    tmp_path, monkeypatch, postgres_engine,
):
    props = setup_catalog(tmp_path, "solo")
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    output_root = tmp_path / "root"
    accounts, mail = build_accounts()
    client = TestClient(ReviewApp(output_root, accounts).app)
    _user_id, old_token = register_confirmed_user(client, mail, "alice")
    email = "alice@test.example"
    client.post("/auth/forgot-password", json={"email": email})
    reset_tok = reset_token(mail.letters[-1][2])
    assert (
        client.post(
            "/auth/reset-password",
            json={"token": reset_tok, "password": "resetpass9"},
        ).status_code
        == 204
    )
    stale_headers = {"Authorization": f"Bearer {old_token}"}
    unknown = str(uuid.uuid4())
    assert (
        client.get(
            f"/reviews/{unknown}/files/report.json",
            headers=stale_headers,
        ).status_code
        == 401
    )
    _unauthorized_review_ws(client, stale_headers)

    login = client.post(
        "/auth/login",
        json={"email": email, "password": "resetpass9"},
    )
    assert login.status_code == 200
    fresh_headers = {"Authorization": f"Bearer {login.json()['token']}"}
    assert (
        client.get(
            f"/reviews/{unknown}/files/report.json",
            headers=fresh_headers,
        ).status_code
        == 404
    )
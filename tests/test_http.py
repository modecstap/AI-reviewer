import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ai_reviewer.ai_pool import AgentRunError
from ai_reviewer.ai_pool.cursor import MissingApiKeyError
from ai_reviewer.http import ReviewApp
from ai_reviewer.properties import AgentDefinitionID
from ai_reviewer.users import AccountApi, AccountSettings, MailDeliveryFailed
from ai_reviewer.run_dir import CSS_FILE, HTML_FILE, PDF_FILE, REPORT_FILE

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_ARTICLE = REPO_ROOT / "tests" / "data" / "test_article.docx"

pytestmark = pytest.mark.usefixtures("clean_users")

_TEST_PASSWORD = "password123"

_ALL_FACT_TYPES = frozenset(
    {
        "ArticlePrepared",
        "AgentStarted",
        "AgentSucceeded",
        "AgentFailed",
        "AgentOutputsAccepted",
        "ReportJsonWritten",
        "ReportPrintStarted",
        "ReportPrintFinished",
        "ReviewCompleted",
        "ReviewFailed",
    }
)
_FORBIDDEN_JSON_KEYS = frozenset(
    {
        "run_dir",
        "cursor_agent_id",
        "request_id",
        "run_id",
        "status",
    }
)


@dataclass
class FakeAgent:
    id: AgentDefinitionID
    context: str
    working_dir: Path

    def run(self) -> None:
        path = self.working_dir / f"{self.id.value}.json"
        path.write_text("[]", encoding="utf-8")


class FailRunFakeAgent(FakeAgent):
    def run(self) -> None:
        raise AgentRunError("agent failed")


@dataclass
class BlockingFakeAgent:
    id: AgentDefinitionID
    context: str
    working_dir: Path
    block: threading.Event

    def run(self) -> None:
        self.block.wait(timeout=30)
        path = self.working_dir / f"{self.id.value}.json"
        path.write_text("[]", encoding="utf-8")


class FakeCursorAgentFactory:
    def __init__(self, model) -> None:
        self._model = model

    def check(self) -> None:
        pass

    def create(
        self, property_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        return FakeAgent(property_id, context, working_dir)

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        pass


class BlockingFakeCursorAgentFactory(FakeCursorAgentFactory):
    def __init__(self, model, block: threading.Event) -> None:
        super().__init__(model)
        self._block = block

    def create(
        self, property_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> BlockingFakeAgent:
        return BlockingFakeAgent(
            property_id, context, working_dir, self._block
        )


class FailIdFakeCursorAgentFactory(FakeCursorAgentFactory):
    def __init__(self, model, fail_ids: frozenset[str]) -> None:
        super().__init__(model)
        self._fail_ids = fail_ids

    def create(
        self, property_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        if property_id.value in self._fail_ids:
            return FailRunFakeAgent(property_id, context, working_dir)
        return FakeAgent(property_id, context, working_dir)


class MissingKeyFakeCursorAgentFactory(FakeCursorAgentFactory):
    def check(self) -> None:
        raise MissingApiKeyError("CURSOR_API_KEY is not set")


def setup_catalog(
    tmp_path,
    *names,
    broken_instruction: frozenset[str] = frozenset(),
    broken_reference: frozenset[str] = frozenset(),
) -> Path:
    props = tmp_path / "props"
    props.mkdir(parents=True, exist_ok=True)
    (props / "IO-structure.md").write_text("IO", encoding="utf-8")
    for name in names:
        directory = props / name
        directory.mkdir(parents=True)
        instruction = directory / "instruction.md"
        if name in broken_instruction:
            instruction.write_bytes(b"\xff\xfe")
        else:
            instruction.write_text(f"in-{name}", encoding="utf-8")
        reference = directory / "reference.md"
        if name in broken_reference:
            reference.write_bytes(b"\xff\xfe")
        else:
            reference.write_text(f"ref-{name}", encoding="utf-8")
    return props


def patch_review_run(
    monkeypatch,
    props: Path,
    factory_class=FakeCursorAgentFactory,
    factory_args: tuple = (),
) -> None:
    monkeypatch.setattr("ai_reviewer.review.run.PROPERTIES_DIR", props)

    def build_factory(model):
        return factory_class(model, *factory_args)

    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory",
        build_factory,
    )


@dataclass
class RecordedMail:
    """In-memory mail fake for HTTP account tests."""

    letters: list[tuple[str, str, str]] = field(default_factory=list)
    fail: bool = False

    def send(self, recipient: str, subject: str, body: str) -> None:
        if self.fail:
            raise MailDeliveryFailed
        self.letters.append((recipient, subject, body))


@dataclass
class HttpTestUsers:
    """Confirmed test users and their login tokens."""

    tokens: dict[str, str]
    ids: dict[str, str]

    def header(self, alias: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.tokens[alias]}"}

    def user_id(self, alias: str) -> str:
        return self.ids[alias]


def account_settings_for_tests() -> AccountSettings:
    return AccountSettings(
        database_url=os.environ["AI_REVIEWER_TEST_DATABASE_URL"].strip(),
        jwt_secret="test",
        public_url="http://127.0.0.1:8000",
        smtp_host="localhost",
        smtp_port=587,
        smtp_username="user",
        smtp_password="secret",
        smtp_from="noreply@test.example",
    )


def build_accounts(mail: RecordedMail | None = None) -> tuple[AccountApi, RecordedMail]:
    recorded = mail or RecordedMail()
    return AccountApi(account_settings_for_tests(), mail=recorded), recorded


def confirmation_token(body: str) -> str:
    marker = "token="
    index = body.rfind(marker)
    assert index != -1
    return body[index + len(marker) :]


def register_confirmed_user(
    client: TestClient,
    mail: RecordedMail,
    alias: str,
    name: str = "n",
) -> tuple[str, str]:
    email = f"{alias}@test.example"
    response = client.post(
        "/auth/register",
        json={"email": email, "password": _TEST_PASSWORD, "name": name},
    )
    assert response.status_code == 201
    user_id = response.json()["id"]
    _, _, body = mail.letters[-1]
    token = confirmation_token(body)
    response = client.get(f"/auth/confirm?token={token}")
    assert response.status_code == 204
    response = client.post(
        "/auth/login",
        json={"email": email, "password": _TEST_PASSWORD},
    )
    assert response.status_code == 200
    return user_id, response.json()["token"]


def make_client(
    tmp_path,
    monkeypatch,
    postgres_engine,
    *catalog_names: str,
    factory_class=FakeCursorAgentFactory,
    factory_args: tuple = (),
    workspace: Path | None = None,
    user_aliases: tuple[str, ...] = ("alice",),
    reuse_auth: HttpTestUsers | None = None,
) -> tuple[TestClient, Path, HttpTestUsers]:
    base = workspace if workspace is not None else tmp_path
    props = setup_catalog(base, *catalog_names)
    patch_review_run(monkeypatch, props, factory_class, factory_args)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    output_root = tmp_path / "root"
    accounts, mail = build_accounts()
    app = ReviewApp(output_root, accounts).app
    client = TestClient(app)
    if reuse_auth is not None:
        return client, output_root, reuse_auth
    tokens: dict[str, str] = {}
    ids: dict[str, str] = {}
    for alias in user_aliases:
        user_id, access_token = register_confirmed_user(
            client,
            mail,
            alias,
            name=alias,
        )
        tokens[alias] = access_token
        ids[alias] = user_id
    return client, output_root, HttpTestUsers(tokens=tokens, ids=ids)


def post_article(client: TestClient, authorization: dict[str, str]) -> str:
    with TEST_ARTICLE.open("rb") as handle:
        response = client.post(
            "/reviews",
            headers=authorization,
            files={
                "article": (
                    "article.docx",
                    handle,
                    "application/vnd.openxmlformats-officedocument"
                    ".wordprocessingml.document",
                ),
            },
        )
    assert response.status_code == 201
    payload = response.json()
    assert "id" in payload
    return payload["id"]


def wait_for_run_dir_count(
    output_root: Path,
    user_id: str,
    count: int,
    timeout: float = 10.0,
) -> list[Path]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run_dirs = numeric_run_dirs(output_root, user_id)
        if len(run_dirs) >= count:
            return run_dirs
        time.sleep(0.02)
    pytest.fail(f"expected {count} run dirs for {user_id}, got {numeric_run_dirs(output_root, user_id)}")


def numeric_run_dirs(output_root: Path, user_id: str) -> list[Path]:
    user_dir = output_root / user_id
    if not user_dir.is_dir():
        return []
    return sorted(
        path for path in user_dir.iterdir() if path.is_dir() and path.name.isdigit()
    )


def read_ws_until_terminal(ws, timeout: float = 60.0) -> list[dict]:
    messages: list[dict] = []
    deadline = time.monotonic() + timeout
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError("websocket did not reach a terminal fact")
        try:
            raw = ws.receive_text()
        except WebSocketDisconnect as error:
            if messages and messages[-1]["type"] in (
                "ReviewCompleted",
                "ReviewFailed",
            ):
                assert error.code == 1000
                return messages
            raise
        payload = json.loads(raw)
        messages.append(payload)
        if payload["type"] in ("ReviewCompleted", "ReviewFailed"):
            with pytest.raises(WebSocketDisconnect) as error_info:
                ws.receive_text()
            assert error_info.value.code == 1000
            return messages


def assert_ws_payloads_clean(payloads: list[dict], output_root: Path) -> None:
    root_text = str(output_root.resolve())
    for payload in payloads:
        assert _FORBIDDEN_JSON_KEYS.isdisjoint(payload.keys())
        for key in ("rejected",):
            if key not in payload:
                continue
            for item in payload[key]:
                assert _FORBIDDEN_JSON_KEYS.isdisjoint(item.keys())
        encoded = json.dumps(payload)
        assert "run_dir" not in encoded
        assert root_text not in encoded
        for value in payload.values():
            if isinstance(value, str):
                assert not value.startswith("/")
                assert ":\\" not in value


def wait_until_complete(
    client: TestClient,
    review_id: str,
    authorization: dict[str, str],
    timeout: float = 60.0,
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(
            f"/reviews/{review_id}/files/report.json",
            headers=authorization,
        )
        if response.status_code == 200:
            return
        if response.status_code == 409:
            body = response.json()
            if body.get("reason") != "review is still running":
                pytest.fail(f"review failed: {body}")
        elif response.status_code != 404:
            pytest.fail(f"unexpected status {response.status_code}: {response.text}")
        time.sleep(0.05)
    pytest.fail("review did not complete in time")


def test_post_returns_201_before_agents_finish(
    tmp_path, monkeypatch, postgres_engine
):
    block = threading.Event()
    client, _root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    with TEST_ARTICLE.open("rb") as handle:
        response = client.post(
            "/reviews",
            headers=auth.header("alice"),
            files={"article": ("article.docx", handle, "application/octet-stream")},
        )
    assert response.status_code == 201
    review_id = response.json()["id"]
    block.set()
    wait_until_complete(client, review_id, auth.header("alice"))


def test_auth_failures_do_not_start_review(tmp_path, monkeypatch, postgres_engine):
    client, output_root, auth = make_client(tmp_path, monkeypatch, postgres_engine, "solo")
    user_id = auth.user_id("alice")

    def count_dirs() -> int:
        return len(numeric_run_dirs(output_root, user_id))

    before = count_dirs()
    response = client.post(
        "/reviews",
        files={"article": ("article.docx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 401
    assert count_dirs() == before

    response = client.post(
        "/reviews",
        headers={"Authorization": "Bearer not-a-jwt"},
        files={"article": ("article.docx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 401
    assert count_dirs() == before

    token = jwt.encode({"name": "x"}, "test", algorithm="HS256")
    response = client.post(
        "/reviews",
        headers={"Authorization": f"Bearer {token}"},
        files={"article": ("article.docx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 401
    assert count_dirs() == before


def test_unsafe_subject_rejected(tmp_path, monkeypatch, postgres_engine):
    client, output_root, _auth = make_client(tmp_path, monkeypatch, postgres_engine, "solo")
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": "../x",
            "name": "x",
            "ver": 1,
            "iat": now,
            "exp": now + 3600,
        },
        "test",
        algorithm="HS256",
    )
    response = client.post(
        "/reviews",
        headers={"Authorization": f"Bearer {token}"},
        files={"article": ("article.docx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 401
    assert not (output_root / "..").exists()
    if output_root.is_dir():
        assert list(output_root.iterdir()) == []


def test_non_docx_upload_returns_400(tmp_path, monkeypatch, postgres_engine):
    client, output_root, auth = make_client(tmp_path, monkeypatch, postgres_engine, "solo")
    response = client.post(
        "/reviews",
        headers=auth.header("alice"),
        files={"article": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    assert numeric_run_dirs(output_root, auth.user_id("alice")) == []


def test_run_artifacts_under_user_numbered_dir(tmp_path, monkeypatch, postgres_engine):
    client, output_root, auth = make_client(tmp_path, monkeypatch, postgres_engine, "solo")
    review_id = post_article(client, auth.header("alice"))
    wait_until_complete(client, review_id, auth.header("alice"))
    run_dirs = numeric_run_dirs(output_root, auth.user_id("alice"))
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]
    assert (run_dir / "article.txt").is_file()
    assert (run_dir / "solo.json").is_file()
    assert (run_dir / REPORT_FILE).is_file()
    assert (run_dir / HTML_FILE).is_file()
    assert (run_dir / CSS_FILE).is_file()
    assert (run_dir / PDF_FILE).is_file()


def test_overlapping_posts_same_user_distinct_run_dirs(
    tmp_path, monkeypatch, postgres_engine
):
    block = threading.Event()
    client, output_root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    header = auth.header("alice")
    user_id = auth.user_id("alice")
    id_first = post_article(client, header)
    id_second = post_article(client, header)
    assert id_first != id_second
    run_dirs = wait_for_run_dir_count(output_root, user_id, 2)
    assert len(run_dirs) == 2
    block.set()
    wait_until_complete(client, id_first, header)
    wait_until_complete(client, id_second, header)


def test_overlapping_posts_different_users(tmp_path, monkeypatch, postgres_engine):
    block = threading.Event()
    client, output_root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
        user_aliases=("alice", "bob"),
    )
    id_alice = post_article(client, auth.header("alice"))
    id_bob = post_article(client, auth.header("bob"))
    wait_for_run_dir_count(output_root, auth.user_id("alice"), 1)
    wait_for_run_dir_count(output_root, auth.user_id("bob"), 1)
    block.set()
    wait_until_complete(client, id_alice, auth.header("alice"))
    wait_until_complete(client, id_bob, auth.header("bob"))


def test_websocket_owner_receives_all_fact_types(
    tmp_path, monkeypatch, postgres_engine
):
    client, output_root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "good",
        "bad",
        factory_class=FailIdFakeCursorAgentFactory,
        factory_args=(frozenset({"bad"}),),
    )
    review_id = post_article(client, auth.header("alice"))
    with client.websocket_connect(
        f"/reviews/{review_id}/events",
        headers=auth.header("alice"),
    ) as websocket:
        payloads = read_ws_until_terminal(websocket)
    types = {item["type"] for item in payloads}
    assert _ALL_FACT_TYPES - {"ReviewFailed"} <= types
    assert payloads[0]["type"] == "ArticlePrepared"
    assert all(item["review_id"] == review_id for item in payloads)
    assert_ws_payloads_clean(payloads, output_root)


def test_websocket_mid_run_replay_and_second_socket(
    tmp_path, monkeypatch, postgres_engine
):
    block = threading.Event()
    client, output_root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    review_id = post_article(client, auth.header("alice"))
    alice_header = auth.header("alice")

    with client.websocket_connect(
        f"/reviews/{review_id}/events",
        headers=alice_header,
    ) as first_socket:
        first_early = json.loads(first_socket.receive_text())
        assert first_early["type"] == "ArticlePrepared"

        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=alice_header,
        ) as second_socket:
            replay = json.loads(second_socket.receive_text())
            assert replay["type"] == "ArticlePrepared"

            block.set()
            first_rest = read_ws_until_terminal(first_socket)
            second_rest = read_ws_until_terminal(second_socket)

    all_first = [first_early, *first_rest]
    all_second = [replay, *second_rest]
    assert all_first[0]["type"] == "ArticlePrepared"
    assert all_second[0]["type"] == "ArticlePrepared"
    assert {item["type"] for item in all_first} >= {
        "ArticlePrepared",
        "ReviewCompleted",
    }
    assert_ws_payloads_clean(all_first + all_second, output_root)


def test_websocket_not_owner_or_unknown_closed_4404(
    tmp_path, monkeypatch, postgres_engine
):
    client, _root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        user_aliases=("alice", "bob"),
    )
    review_id = post_article(client, auth.header("alice"))
    unknown = str(uuid.uuid4())

    response = client.get(
        f"/reviews/{review_id}/files/report.json",
        headers=auth.header("bob"),
    )
    assert response.status_code == 404

    response = client.get(
        f"/reviews/{unknown}/files/report.json",
        headers=auth.header("alice"),
    )
    assert response.status_code == 404

    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=auth.header("bob"),
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4404

    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{unknown}/events",
            headers=auth.header("alice"),
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4404

    wait_until_complete(client, review_id, auth.header("alice"))


def test_get_report_files_after_complete(tmp_path, monkeypatch, postgres_engine):
    client, _root, auth = make_client(tmp_path, monkeypatch, postgres_engine, "solo")
    review_id = post_article(client, auth.header("alice"))
    wait_until_complete(client, review_id, auth.header("alice"))

    expectations = {
        "report.json": "application/json",
        "report.pdf": "application/pdf",
        "report.html": "text/html; charset=utf-8",
        "report.css": "text/css; charset=utf-8",
    }
    for name, media_type in expectations.items():
        response = client.get(
            f"/reviews/{review_id}/files/{name}",
            headers=auth.header("alice"),
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith(
            media_type.split(";")[0]
        )
        assert response.content


def test_get_report_while_running_and_after_failure(
    tmp_path, monkeypatch, postgres_engine
):
    block = threading.Event()
    client_running, _root, auth = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    alice_header = auth.header("alice")
    running_id = post_article(client_running, alice_header)
    response = client_running.get(
        f"/reviews/{running_id}/files/report.json",
        headers=alice_header,
    )
    assert response.status_code == 409
    assert response.json() == {"reason": "review is still running"}
    block.set()
    wait_until_complete(client_running, running_id, alice_header)

    client_failed, _root, _auth_failed = make_client(
        tmp_path,
        monkeypatch,
        postgres_engine,
        "solo",
        factory_class=MissingKeyFakeCursorAgentFactory,
        workspace=tmp_path / "failed",
        user_aliases=(),
        reuse_auth=auth,
    )
    failed_header = auth.header("alice")
    failed_id = post_article(client_failed, failed_header)
    deadline = time.monotonic() + 60.0
    while time.monotonic() < deadline:
        response = client_failed.get(
            f"/reviews/{failed_id}/files/report.json",
            headers=failed_header,
        )
        if response.status_code == 409 and response.json().get("reason") != (
            "review is still running"
        ):
            assert "CURSOR_API_KEY" in response.json()["reason"]
            break
        time.sleep(0.05)
    else:
        pytest.fail("review did not fail in time")

    with client_failed.websocket_connect(
        f"/reviews/{failed_id}/events",
        headers=failed_header,
    ) as websocket:
        payloads = read_ws_until_terminal(websocket)
    assert any(item["type"] == "ReviewFailed" for item in payloads)


def test_openapi_documents_review_events_websocket(tmp_path, postgres_engine):
    accounts, _mail = build_accounts()
    client = TestClient(ReviewApp(tmp_path, accounts).app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    path_item = response.json()["paths"]["/reviews/{review_id}/events"]
    operation = path_item["get"]
    assert operation["x-websocket"] is True
    param_names = {item["name"] for item in operation["parameters"]}
    assert param_names == {"review_id"}


def test_new_registry_forgets_old_review_id(
    tmp_path, monkeypatch, postgres_engine
):
    props = setup_catalog(tmp_path, "solo")
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    output_root = tmp_path / "root"
    accounts, mail = build_accounts()
    first_client = TestClient(ReviewApp(output_root, accounts).app)
    user_id, token = register_confirmed_user(first_client, mail, "alice")
    header = {"Authorization": f"Bearer {token}"}

    review_id = post_article(first_client, header)
    wait_until_complete(first_client, review_id, header)
    assert numeric_run_dirs(output_root, user_id)

    second_accounts, _mail2 = build_accounts()
    second_client = TestClient(ReviewApp(output_root, second_accounts).app)
    response = second_client.get(
        f"/reviews/{review_id}/files/report.json",
        headers=header,
    )
    assert response.status_code == 404
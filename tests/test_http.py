import json
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from ai_reviewer.ai_pool import AgentRunError
from ai_reviewer.ai_pool.cursor import MissingApiKeyError
from ai_reviewer.http import ReviewApp
from ai_reviewer.properties import AgentDefinitionID
from ai_reviewer.run_dir.files import (
    CSS_FILE,
    HTML_FILE,
    PDF_FILE,
    REPORT_FILE,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_ARTICLE = REPO_ROOT / "tests" / "data" / "test_article.docx"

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
        self, agent_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        return FakeAgent(agent_id, context, working_dir)

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        pass


class BlockingFakeCursorAgentFactory(FakeCursorAgentFactory):
    def __init__(self, model, block: threading.Event) -> None:
        super().__init__(model)
        self._block = block

    def create(
        self, agent_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> BlockingFakeAgent:
        return BlockingFakeAgent(agent_id, context, working_dir, self._block)


class FailIdFakeCursorAgentFactory(FakeCursorAgentFactory):
    def __init__(self, model, fail_ids: frozenset[str]) -> None:
        super().__init__(model)
        self._fail_ids = fail_ids

    def create(
        self, agent_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        if agent_id.value in self._fail_ids:
            return FailRunFakeAgent(agent_id, context, working_dir)
        return FakeAgent(agent_id, context, working_dir)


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


def auth_header(subject: str, name: str = "n") -> dict[str, str]:
    token = jwt.encode(
        {"sub": subject, "name": name},
        "test",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def make_client(
    tmp_path,
    monkeypatch,
    *catalog_names: str,
    factory_class=FakeCursorAgentFactory,
    factory_args: tuple = (),
    workspace: Path | None = None,
) -> tuple[TestClient, Path]:
    base = workspace if workspace is not None else tmp_path
    props = setup_catalog(base, *catalog_names)
    patch_review_run(monkeypatch, props, factory_class, factory_args)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    output_root = tmp_path / "root"
    client = TestClient(ReviewApp(output_root).app)
    return client, output_root


def post_article(client: TestClient, subject: str) -> str:
    with TEST_ARTICLE.open("rb") as handle:
        response = client.post(
            "/reviews",
            headers=auth_header(subject),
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
    client: TestClient, review_id: str, subject: str, timeout: float = 60.0
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(
            f"/reviews/{review_id}/files/report.json",
            headers=auth_header(subject),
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


def test_post_returns_201_before_agents_finish(tmp_path, monkeypatch):
    block = threading.Event()
    client, _root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    with TEST_ARTICLE.open("rb") as handle:
        response = client.post(
            "/reviews",
            headers=auth_header("alice"),
            files={"article": ("article.docx", handle, "application/octet-stream")},
        )
    assert response.status_code == 201
    review_id = response.json()["id"]
    block.set()
    wait_until_complete(client, review_id, "alice")


def test_auth_failures_do_not_start_review(tmp_path, monkeypatch):
    client, output_root = make_client(tmp_path, monkeypatch, "solo")
    subject = "alice"

    def count_dirs() -> int:
        return len(numeric_run_dirs(output_root, subject))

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


def test_unsafe_subject_rejected(tmp_path, monkeypatch):
    client, output_root = make_client(tmp_path, monkeypatch, "solo")
    response = client.post(
        "/reviews",
        headers=auth_header("../x"),
        files={"article": ("article.docx", b"x", "application/octet-stream")},
    )
    assert response.status_code == 401
    assert not (output_root / "..").exists()
    if output_root.is_dir():
        assert list(output_root.iterdir()) == []


def test_non_docx_upload_returns_400(tmp_path, monkeypatch):
    client, output_root = make_client(tmp_path, monkeypatch, "solo")
    response = client.post(
        "/reviews",
        headers=auth_header("alice"),
        files={"article": ("notes.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 400
    assert numeric_run_dirs(output_root, "alice") == []


def test_run_artifacts_under_user_numbered_dir(tmp_path, monkeypatch):
    client, output_root = make_client(tmp_path, monkeypatch, "solo")
    review_id = post_article(client, "alice")
    wait_until_complete(client, review_id, "alice")
    run_dirs = numeric_run_dirs(output_root, "alice")
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]
    assert (run_dir / "article.txt").is_file()
    assert (run_dir / "solo.json").is_file()
    assert (run_dir / REPORT_FILE).is_file()
    assert (run_dir / HTML_FILE).is_file()
    assert (run_dir / CSS_FILE).is_file()
    assert (run_dir / PDF_FILE).is_file()


def test_overlapping_posts_same_user_distinct_run_dirs(tmp_path, monkeypatch):
    block = threading.Event()
    client, output_root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    id_first = post_article(client, "alice")
    id_second = post_article(client, "alice")
    assert id_first != id_second
    run_dirs = wait_for_run_dir_count(output_root, "alice", 2)
    assert len(run_dirs) == 2
    block.set()
    wait_until_complete(client, id_first, "alice")
    wait_until_complete(client, id_second, "alice")


def test_overlapping_posts_different_users(tmp_path, monkeypatch):
    block = threading.Event()
    client, output_root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    id_alice = post_article(client, "alice")
    id_bob = post_article(client, "bob")
    wait_for_run_dir_count(output_root, "alice", 1)
    wait_for_run_dir_count(output_root, "bob", 1)
    block.set()
    wait_until_complete(client, id_alice, "alice")
    wait_until_complete(client, id_bob, "bob")


def test_websocket_owner_receives_all_fact_types(tmp_path, monkeypatch):
    client, output_root = make_client(
        tmp_path,
        monkeypatch,
        "good",
        "bad",
        factory_class=FailIdFakeCursorAgentFactory,
        factory_args=(frozenset({"bad"}),),
    )
    review_id = post_article(client, "alice")
    with client.websocket_connect(
        f"/reviews/{review_id}/events",
        headers=auth_header("alice"),
    ) as websocket:
        payloads = read_ws_until_terminal(websocket)
    types = {item["type"] for item in payloads}
    assert _ALL_FACT_TYPES - {"ReviewFailed"} <= types
    assert payloads[0]["type"] == "ArticlePrepared"
    assert all(item["review_id"] == review_id for item in payloads)
    assert_ws_payloads_clean(payloads, output_root)


def test_websocket_mid_run_replay_and_second_socket(tmp_path, monkeypatch):
    block = threading.Event()
    client, output_root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    review_id = post_article(client, "alice")

    with client.websocket_connect(
        f"/reviews/{review_id}/events",
        headers=auth_header("alice"),
    ) as first_socket:
        first_early = json.loads(first_socket.receive_text())
        assert first_early["type"] == "ArticlePrepared"

        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=auth_header("alice"),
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


def test_websocket_not_owner_or_unknown_closed_4404(tmp_path, monkeypatch):
    client, _root = make_client(tmp_path, monkeypatch, "solo")
    review_id = post_article(client, "alice")
    unknown = str(uuid.uuid4())

    response = client.get(
        f"/reviews/{review_id}/files/report.json",
        headers=auth_header("bob"),
    )
    assert response.status_code == 404

    response = client.get(
        f"/reviews/{unknown}/files/report.json",
        headers=auth_header("alice"),
    )
    assert response.status_code == 404

    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{review_id}/events",
            headers=auth_header("bob"),
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4404

    with pytest.raises(WebSocketDisconnect) as error_info:
        with client.websocket_connect(
            f"/reviews/{unknown}/events",
            headers=auth_header("alice"),
        ) as websocket:
            websocket.receive_text()
    assert error_info.value.code == 4404

    wait_until_complete(client, review_id, "alice")


def test_get_report_files_after_complete(tmp_path, monkeypatch):
    client, _root = make_client(tmp_path, monkeypatch, "solo")
    review_id = post_article(client, "alice")
    wait_until_complete(client, review_id, "alice")

    expectations = {
        "report.json": "application/json",
        "report.pdf": "application/pdf",
        "report.html": "text/html; charset=utf-8",
        "report.css": "text/css; charset=utf-8",
    }
    for name, media_type in expectations.items():
        response = client.get(
            f"/reviews/{review_id}/files/{name}",
            headers=auth_header("alice"),
        )
        assert response.status_code == 200
        assert response.headers["content-type"].startswith(
            media_type.split(";")[0]
        )
        assert response.content


def test_get_report_while_running_and_after_failure(tmp_path, monkeypatch):
    block = threading.Event()
    client_running, _root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=BlockingFakeCursorAgentFactory,
        factory_args=(block,),
    )
    running_id = post_article(client_running, "alice")
    response = client_running.get(
        f"/reviews/{running_id}/files/report.json",
        headers=auth_header("alice"),
    )
    assert response.status_code == 409
    assert response.json() == {"reason": "review is still running"}
    block.set()
    wait_until_complete(client_running, running_id, "alice")

    client_failed, _root = make_client(
        tmp_path,
        monkeypatch,
        "solo",
        factory_class=MissingKeyFakeCursorAgentFactory,
        workspace=tmp_path / "failed",
    )
    failed_id = post_article(client_failed, "alice")
    deadline = time.monotonic() + 60.0
    while time.monotonic() < deadline:
        response = client_failed.get(
            f"/reviews/{failed_id}/files/report.json",
            headers=auth_header("alice"),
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
        headers=auth_header("alice"),
    ) as websocket:
        payloads = read_ws_until_terminal(websocket)
    assert any(item["type"] == "ReviewFailed" for item in payloads)


def test_openapi_documents_review_events_websocket(tmp_path):
    client = TestClient(ReviewApp(tmp_path).app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    path_item = response.json()["paths"]["/reviews/{review_id}/events"]
    operation = path_item["get"]
    assert operation["x-websocket"] is True
    param_names = {item["name"] for item in operation["parameters"]}
    assert param_names == {"review_id"}


def test_new_registry_forgets_old_review_id(tmp_path, monkeypatch):
    props = setup_catalog(tmp_path, "solo")
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    output_root = tmp_path / "root"

    first_client = TestClient(ReviewApp(output_root).app)
    review_id = post_article(first_client, "alice")
    wait_until_complete(first_client, review_id, "alice")
    assert numeric_run_dirs(output_root, "alice")

    second_client = TestClient(ReviewApp(output_root).app)
    response = second_client.get(
        f"/reviews/{review_id}/files/report.json",
        headers=auth_header("alice"),
    )
    assert response.status_code == 404
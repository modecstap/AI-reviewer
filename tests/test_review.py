import logging
import re
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from ai_reviewer.ai_pool import AgentRunError, NoAgentsError, PoolStartError
from ai_reviewer.ai_pool.cursor import MissingApiKeyError
from ai_reviewer.brief import PropertyDocsError
from ai_reviewer.errors import ReviewError
from ai_reviewer.cmd.review import ReviewCommandLine
from ai_reviewer.http.live import ReviewRegistry
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalogError
from ai_reviewer.report import ReportFactory
from ai_reviewer.review import ReviewRun
from ai_reviewer.review.requirements import ReviewArticle
from ai_reviewer.run_dir import RunDirWriteError, RunDirs
from ai_reviewer.users import User

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_ARTICLE = REPO_ROOT / "tests" / "data" / "test_article.docx"


@dataclass
class FakeAgent:
    id: AgentDefinitionID
    context: str
    working_dir: Path

    def run(self) -> None:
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


class WriteThenFailFakeAgent(FakeAgent):
    def run(self) -> None:
        path = self.working_dir / f"{self.id.value}.json"
        path.write_text("[]", encoding="utf-8")
        raise AgentRunError("agent failed after write")


class WriteThenFailFakeCursorAgentFactory(FakeCursorAgentFactory):
    def create(
        self, property_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        return WriteThenFailFakeAgent(property_id, context, working_dir)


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


def patch_review_run(monkeypatch, props: Path) -> None:
    monkeypatch.setattr("ai_reviewer.review.run.PROPERTIES_DIR", props)
    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory", FakeCursorAgentFactory
    )


def publish_review(
    monkeypatch, props: Path, output_dir: Path, article: Path = TEST_ARTICLE
) -> ReviewRun:
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    review = ReviewRun()
    review.broker.publish(ReviewArticle(article, output_dir))
    return review


def test_review_error_hierarchy():
    assert issubclass(MissingApiKeyError, PoolStartError)
    assert issubclass(PoolStartError, ReviewError)
    assert issubclass(RunDirWriteError, OSError)
    assert issubclass(RunDirWriteError, ReviewError)


def test_all_property_docs_fail(tmp_path, monkeypatch):
    props = setup_catalog(
        tmp_path,
        "alpha",
        "beta",
        broken_instruction=frozenset({"alpha", "beta"}),
    )
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")

    with pytest.raises(PropertyDocsError, match="^cannot read property docs:"):
        ReviewRun().broker.publish(ReviewArticle(TEST_ARTICLE, tmp_path / "runs"))

    assert not (tmp_path / "runs" / "1").exists()


def test_mixed_property_docs_and_agents(tmp_path, monkeypatch):
    props = setup_catalog(
        tmp_path, "good", "bad", broken_instruction=frozenset({"bad"})
    )
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")

    with pytest.raises(PropertyDocsError, match="^cannot read property docs:"):
        ReviewRun().broker.publish(ReviewArticle(TEST_ARTICLE, tmp_path / "runs"))

    assert not (tmp_path / "runs" / "1").exists()


def test_broken_reference_fails_preflight_without_run_dir(tmp_path, monkeypatch):
    props = setup_catalog(
        tmp_path, "alpha", broken_reference=frozenset({"alpha"})
    )
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")

    with pytest.raises(PropertyCatalogError, match="^cannot read "):
        ReviewRun().broker.publish(ReviewArticle(TEST_ARTICLE, tmp_path / "runs"))

    assert not (tmp_path / "runs" / "1").exists()


def test_empty_catalog_removes_run_dir(tmp_path, monkeypatch):
    props = setup_catalog(tmp_path)
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")

    with pytest.raises(NoAgentsError, match="^no agents registered$"):
        ReviewRun().broker.publish(ReviewArticle(TEST_ARTICLE, tmp_path / "runs"))

    assert not (tmp_path / "runs" / "1").exists()


def test_concurrent_run_dirs_create_distinct_numbers(tmp_path):
    output_dir = tmp_path / "runs"
    layout = RunDirs()
    article = "marked-up article"
    results: list[Path] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def create_run() -> None:
        try:
            run_dir = layout.create(output_dir, article)
            with lock:
                results.append(run_dir.path)
        except BaseException as error:
            with lock:
                errors.append(error)

    threads = [threading.Thread(target=create_run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not errors
    assert len(results) == 2
    numbers = {path.name for path in results}
    assert len(numbers) == 2
    for path in results:
        assert path.is_dir()
        assert (path / "article.txt").read_text(encoding="utf-8", newline="") == article


def test_run_dir_numbering(tmp_path, monkeypatch, caplog):
    runs = tmp_path / "runs"
    for name in ("1", "7", "x"):
        (runs / name).mkdir(parents=True)
    props = setup_catalog(tmp_path, "solo")

    with caplog.at_level(logging.INFO):
        review = publish_review(monkeypatch, props, runs)

    assert review.outcome.path == runs / "8"
    assert (review.outcome.path / "solo.json").is_file()
    assert (review.outcome.path / "report.json").is_file()
    assert "solo" in caplog.text


def test_missing_api_key(tmp_path, monkeypatch):
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)

    with pytest.raises(MissingApiKeyError, match="^CURSOR_API_KEY is not set$"):
        ReviewRun().broker.publish(ReviewArticle(TEST_ARTICLE, tmp_path / "out"))

    assert not (tmp_path / "out").exists()


def test_cli_missing_api_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    out = tmp_path / "out"

    code = ReviewCommandLine().run([str(TEST_ARTICLE), str(out)])

    assert code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert re.search(r"^error: ", captured.err, re.MULTILINE)
    assert "CURSOR_API_KEY is not set" in captured.err
    assert not out.exists()


def test_report_build_failure_keeps_run_dir(tmp_path, monkeypatch, capsys):
    props = setup_catalog(tmp_path, "solo")
    patch_review_run(monkeypatch, props)
    monkeypatch.setenv("CURSOR_API_KEY", "key")

    def boom(*_args, **_kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(ReportFactory, "from_claims", boom)

    runs = tmp_path / "runs"
    code = ReviewCommandLine().run([str(TEST_ARTICLE), str(runs)])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert re.search(r"^error: ", captured.err, re.MULTILINE)
    assert "boom" in captured.err
    assert (runs / "1").is_dir()

    article_copy = tmp_path / "article.docx"
    shutil.copy(TEST_ARTICLE, article_copy)
    registry = ReviewRegistry(tmp_path / "http")
    user = User(id="user-1", name="alice")
    review_id = registry.start(user, article_copy)
    deadline = time.monotonic() + 30.0
    live = None
    while time.monotonic() < deadline:
        live = registry.lookup(user, review_id)
        if live is not None and not live.report_file("report.json").running:
            break
        time.sleep(0.05)
    else:
        pytest.fail("http review did not finish in time")
    assert live is not None
    answer = live.report_file("report.json")
    assert answer.failed_reason is not None
    assert "boom" in answer.failed_reason


def test_failed_agent_run_completes_without_property_file(
    tmp_path, monkeypatch
):
    props = setup_catalog(tmp_path, "solo")
    monkeypatch.setattr("ai_reviewer.review.run.PROPERTIES_DIR", props)
    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory",
        WriteThenFailFakeCursorAgentFactory,
    )
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    runs = tmp_path / "runs"
    review = ReviewRun()
    review.broker.publish(ReviewArticle(TEST_ARTICLE, runs))
    run_path = review.outcome.path

    assert run_path.is_dir()
    assert (run_path / "report.json").is_file()
    assert not (run_path / "solo.json").exists()
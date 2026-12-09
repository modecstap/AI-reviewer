from dataclasses import dataclass
from pathlib import Path

import pytest

from ai_reviewer.ai_pool import PoolStartError
from ai_reviewer.ai_pool.cursor import MissingApiKeyError
from ai_reviewer.brief import PropertyDocsError
from ai_reviewer.errors import ReviewError
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.review import PROPERTIES_DIR, ReviewRun
from ai_reviewer.run_dir import RunDirWriteError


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
        self, agent_id: AgentDefinitionID, context: str, working_dir: Path
    ) -> FakeAgent:
        return FakeAgent(agent_id, context, working_dir)


def setup_catalog(tmp_path, *names, broken: frozenset[str] = frozenset()):
    props = tmp_path / "props"
    props.mkdir(parents=True, exist_ok=True)
    (props / "IO-structure.md").write_text("IO", encoding="utf-8")
    for name in names:
        directory = props / name
        directory.mkdir(parents=True)
        (directory / "instruction.md").write_text(f"in-{name}", encoding="utf-8")
        reference = directory / "reference.md"
        if name in broken:
            reference.write_bytes(b"\xff\xfe")
        else:
            reference.write_text(f"ref-{name}", encoding="utf-8")
    return PropertyCatalog(props)


def test_review_error_hierarchy():
    assert issubclass(MissingApiKeyError, PoolStartError)
    assert issubclass(PoolStartError, ReviewError)
    assert issubclass(RunDirWriteError, OSError)
    assert issubclass(RunDirWriteError, ReviewError)


def test_all_property_docs_fail(tmp_path, monkeypatch):
    catalog = setup_catalog(tmp_path, "alpha", "beta", broken=frozenset({"alpha", "beta"}))
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory", FakeCursorAgentFactory
    )

    with pytest.raises(PropertyDocsError, match="^cannot read property docs:"):
        ReviewRun().run_agents(catalog, "article", tmp_path / "runs")

    assert not (tmp_path / "runs" / "1").exists()


def test_mixed_property_docs_and_agents(tmp_path, monkeypatch):
    catalog = setup_catalog(tmp_path, "good", "bad", broken=frozenset({"bad"}))
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory", FakeCursorAgentFactory
    )

    run_dir = ReviewRun().run_agents(
        catalog, "article text", tmp_path / "runs"
    )

    path = run_dir.path
    assert path.name == "1"
    assert (path / "article.txt").read_text(encoding="utf-8") == "article text"
    assert (path / "good.json").is_file()
    assert not (path / "bad.json").exists()


def test_run_dir_numbering_via_run_agents(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    for name in ("1", "7", "x"):
        (runs / name).mkdir(parents=True)
    catalog = setup_catalog(tmp_path, "solo")
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.review.run.CursorAgentFactory", FakeCursorAgentFactory
    )

    run_dir = ReviewRun().run_agents(catalog, "text", runs)

    assert run_dir.path == runs / "8"
    assert (run_dir.path / "solo.json").is_file()


def test_missing_api_key_via_run_agents(tmp_path, monkeypatch):
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    catalog = PropertyCatalog(PROPERTIES_DIR)

    with pytest.raises(MissingApiKeyError, match="^CURSOR_API_KEY is not set$"):
        ReviewRun().run_agents(catalog, "x", tmp_path / "out")

    assert not (tmp_path / "out").exists()
from dataclasses import dataclass
from pathlib import Path

import pytest

from ai_reviewer.ai_pool.cursor import MissingApiKeyError
from ai_reviewer.brief import PropertyDocsError
from ai_reviewer.main import PROPERTIES_DIR, ReviewCommandLine
from ai_reviewer.properties import PropertyCatalog

ROOT = Path(__file__).resolve().parent.parent
ARTICLE = ROOT / "tests" / "data" / "test_article.docx"


@dataclass
class FakeAgent:
    id: str
    context: str
    working_dir: Path

    def run(self) -> None:
        path = self.working_dir / f"{self.id}.json"
        path.write_text("[]", encoding="utf-8")


class FakeCursorAgentFactory:
    def __init__(self, model) -> None:
        self._model = model

    def check(self) -> None:
        pass

    def create(
        self, agent_id: str, context: str, working_dir: Path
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


def test_missing_article(tmp_path, capsys):
    assert (
        ReviewCommandLine().run(
            [str(tmp_path / "missing.docx"), str(tmp_path / "out")]
        )
        == 1
    )
    assert capsys.readouterr().err.startswith("error: ")
    assert not (tmp_path / "out").exists()


def test_missing_api_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    monkeypatch.setenv("CURSOR_API_KEY", "")
    out_dir = tmp_path / "out"
    code = ReviewCommandLine().run([str(ARTICLE), str(out_dir)])

    assert code == 1
    assert "CURSOR_API_KEY is not set" in capsys.readouterr().err
    assert not out_dir.exists()


def test_all_property_docs_fail(tmp_path, monkeypatch):
    catalog = setup_catalog(tmp_path, "alpha", "beta", broken=frozenset({"alpha", "beta"}))
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.main.CursorAgentFactory", FakeCursorAgentFactory
    )

    with pytest.raises(PropertyDocsError, match="^cannot read property docs:"):
        ReviewCommandLine._run_agents(catalog, "article", tmp_path / "runs")

    assert not (tmp_path / "runs" / "1").exists()


def test_mixed_property_docs_and_agents(tmp_path, monkeypatch):
    catalog = setup_catalog(tmp_path, "good", "bad", broken=frozenset({"bad"}))
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.main.CursorAgentFactory", FakeCursorAgentFactory
    )

    run_dir = ReviewCommandLine._run_agents(
        catalog, "article text", tmp_path / "runs"
    )

    assert run_dir.name == "1"
    assert (run_dir / "article.txt").read_text(encoding="utf-8") == "article text"
    assert (run_dir / "good.json").is_file()
    assert not (run_dir / "bad.json").exists()


def test_run_dir_numbering_via_cli(tmp_path, monkeypatch):
    runs = tmp_path / "runs"
    for name in ("1", "7", "x"):
        (runs / name).mkdir(parents=True)
    catalog = setup_catalog(tmp_path, "solo")
    monkeypatch.setenv("CURSOR_API_KEY", "key")
    monkeypatch.setattr(
        "ai_reviewer.main.CursorAgentFactory", FakeCursorAgentFactory
    )

    run_dir = ReviewCommandLine._run_agents(catalog, "text", runs)

    assert run_dir == runs / "8"
    assert (run_dir / "solo.json").is_file()


def test_missing_api_key_via_run_agents(tmp_path, monkeypatch):
    monkeypatch.delenv("CURSOR_API_KEY", raising=False)
    catalog = PropertyCatalog(PROPERTIES_DIR)

    with pytest.raises(MissingApiKeyError, match="^CURSOR_API_KEY is not set$"):
        ReviewCommandLine._run_agents(catalog, "x", tmp_path / "out")

    assert not (tmp_path / "out").exists()
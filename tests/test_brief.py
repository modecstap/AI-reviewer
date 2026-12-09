import pytest

from ai_reviewer.brief import PromptBuilder, PropertyDocsError
from ai_reviewer.properties import AgentDefinition, AgentDefinitionID
from ai_reviewer.run_dir import RunDir, PropertyFile


def make_property(tmp_path, name, reference=True):
    props = tmp_path / "props"
    (props / name).mkdir(parents=True)
    (props / "IO-structure.md").write_text("IO-MARKER", encoding="utf-8")
    (props / name / "instruction.md").write_text(f"INSTR-{name}", encoding="utf-8")
    if reference:
        (props / name / "reference.md").write_text(f"REF-{name}", encoding="utf-8")
    return AgentDefinition(
        AgentDefinitionID(name),
        props / "IO-structure.md",
        props / name / "instruction.md",
        props / name / "reference.md",
    )


def test_prompt_markers_and_posix_paths(tmp_path):
    run_path = tmp_path / "run"
    run_path.mkdir()
    (run_path / "article.txt").write_text("text", encoding="utf-8")
    agent = make_property(tmp_path, "alpha")
    run_dir = RunDir(run_path)

    prompt = PromptBuilder().build(agent, run_dir)

    assert "IO-MARKER" in prompt
    assert "INSTR-alpha" in prompt
    assert "REF-alpha" in prompt
    posix = run_path.as_posix()
    assert f"file {posix}/article.txt." in prompt
    assert f"file {posix}/alpha.json," in prompt


@pytest.mark.parametrize(
    "broken",
    ["missing_reference", "bad_utf8"],
    ids=["missing_reference", "bad_utf8"],
)
def test_build_docs_failure_raises_property_docs_error(tmp_path, broken):
    agent = make_property(tmp_path, "prop", reference=broken != "missing_reference")
    if broken == "bad_utf8":
        agent.instruction.write_bytes(b"\xff")
    run_path = tmp_path / "run"
    run_path.mkdir()
    with pytest.raises(PropertyDocsError) as error:
        PromptBuilder().build(agent, RunDir(run_path))
    assert str(error.value).startswith("cannot read property docs: ")


@pytest.mark.parametrize(
    "content, expected",
    [
        (None, "silent.json not written"),
        (b"\xff", "invalid JSON:"),
        ("{}", "JSON root is not an array"),
        ("[]", None),
    ],
    ids=["missing", "bad_utf8", "not_array", "valid"],
)
def test_property_file_check(tmp_path, content, expected):
    path = tmp_path / "silent.json"
    if content is not None:
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")

    reason = PropertyFile().check(path)

    if expected is None:
        assert reason is None
    elif expected.endswith(":"):
        assert reason is not None and reason.startswith(expected)
    else:
        assert reason == expected


def test_property_file_remove(tmp_path):
    path = tmp_path / "out.json"
    path.write_text("[]", encoding="utf-8")

    PropertyFile().remove(path)

    assert not path.exists()
    PropertyFile().remove(path)
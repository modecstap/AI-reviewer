from pathlib import Path

from ai_reviewer.cmd.review import ReviewCommandLine

ROOT = Path(__file__).resolve().parent.parent
ARTICLE = ROOT / "tests" / "data" / "test_article.docx"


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
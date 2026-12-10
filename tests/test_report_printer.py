import json
import re
from datetime import date
from html import escape
from pathlib import Path

import pytest

from ai_reviewer.article import ArticleText, Chapter, ChapterName, ParagraphID
from ai_reviewer.claims import Claim, Place
from ai_reviewer.properties import AgentDefinitionID, PropertyCatalog
from ai_reviewer.report import (
    ReportChapter,
    ReportFactory,
    ReportFormatError,
    ReportParagraph,
    WriteStrategyFactory,
)
from ai_reviewer.report.printer import ENGLISH_LABELS, RUSSIAN_LABELS, ReportPrinter
from ai_reviewer.report.printer.claim_pages import ClaimPagesRenderer
from ai_reviewer.report.printer.pdf import PdfRenderer
from ai_reviewer.report.printer.printer import STYLESHEET
from ai_reviewer.report.printer.statistics import StatisticsPageRenderer
from ai_reviewer.report.printer.title_page import TitlePageRenderer
from ai_reviewer.run_dir import PrintedReport, RunDir, RunDirReadError, RunDirWriter
from ai_reviewer.splitter import NO_HEADING

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_RUN = Path(__file__).resolve().parent / "fixtures" / "printed_report"
FIXTURE_PDF = FIXTURE_RUN / "report.pdf"
CATALOG = PropertyCatalog(ROOT / "properties")
RU = RUSSIAN_LABELS.with_names(CATALOG.names("ru"))
EN = ENGLISH_LABELS.with_names(CATALOG.names("en"))

printer = ReportPrinter(title_page=TitlePageRenderer(today=lambda: date(2026, 10, 9)))

FULL = {"quote": "c1 quote", "problem": "c1 problem", "types": [{"number": 1, "name": "Hedging"}], "extra": ["fix c1"]}
SAMPLE_REPORT = [{"chapter": "Введение", "claims": [
    {"paragraph": 1},
    {"paragraph": 3,
     "caution": [FULL, {"quote": "c2 quote", "problem": "c2 problem"}],
     "structure": [{"quote": "s1 <i>", "problem": "s1 & problem", "types": [{"name": "Order"}]}]},
]}]


def claim(**fields):
    return Claim(Place(ChapterName("A"), ParagraphID(1)), fields)


def make_run_dir(tmp_path, chapters, report):
    run_dir = tmp_path / "1"
    run_dir.mkdir()
    article = ArticleText().write([
        Chapter(ChapterName(name), paragraphs) for name, paragraphs in chapters
    ])
    (run_dir / "article.txt").write_text(article, encoding="utf-8", newline="")
    (run_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return run_dir


def load_report(run_dir):
    run_dir = RunDir(run_dir)
    return ReportFactory().from_json(
        run_dir.read_report_text(), run_dir.read_article()
    ).chapters


def copy_fixture_run_dir(tmp_path):
    run_dir = tmp_path / "1"
    run_dir.mkdir()
    for name in ("article.txt", "report.json"):
        text = (FIXTURE_RUN / name).read_text(encoding="utf-8")
        (run_dir / name).write_text(text, encoding="utf-8", newline="")
    return run_dir


def laid_out_pages(html, css=None):
    css = printer.css() if css is None else css
    return PdfRenderer(STYLESHEET).document(html, css).pages


def laid_out_text(html, css):
    return "".join(
        box.text
        for page in laid_out_pages(html, css)
        for box in page._page_box.descendants()
        if hasattr(box, "text")
    )


def page_texts(page):
    return [
        box.text
        for box in page._page_box.descendants()
        if getattr(box, "text", None)
    ]


def anchor_pages(pages, name):
    found = [i for i, page in enumerate(pages) if name in page.anchors]
    return found[0], found[-1]


def sample_report(tmp_path):
    chapters = [(NO_HEADING, ["n"]), ("Введение", ["p1 <b> & x\nline2", "p2", "p3"]), ("Пусто", ["e"])]
    return load_report(make_run_dir(tmp_path, chapters, SAMPLE_REPORT))


def test_content_order_and_escaping(tmp_path):
    html = printer.html(sample_report(tmp_path), RU)
    title_end, chapter_start = html.index('class="statistics"'), html.index('class="chapter"')
    title, statistics, chapters = html[:title_end], html[title_end:chapter_start], html[chapter_start:]

    assert html.index('class="title"') < title_end < chapter_start
    assert "&lt;b&gt; &amp; x\nline2" in html and "<b>" not in html
    assert "s1 &lt;i&gt;" in html and "s1 &amp; problem" in html
    assert all(absent not in chapters for absent in ["p2", "Пусто", NO_HEADING])
    assert html.index("c1 quote") < html.index("c2 quote") < html.index("s1 &lt;i&gt;")
    assert 'class="ordinal"' not in html
    assert html.count("<h3>") == 3
    assert all(part in title for part in ["VSRT", "AI-Reviewer", "09.10.2026"])
    assert "<strong>" not in title and "Всего претензий" not in title
    assert '<p class="total-claims"><span class="label">Всего претензий</span> 3</p>' in statistics
    assert "<strong>" not in statistics
    assert "caution" not in html and "structure" not in html and "Претензии по свойствам" not in html
    assert "Проблема" in html
    assert "Типы" not in chapters
    assert "Корректировки" not in html and "fix c1" not in html


def test_english_labels_keep_data(tmp_path):
    html = printer.html(sample_report(tmp_path), EN)

    assert 'lang="en"' in html and "October 9, 2026" in html and "Problem" in html
    assert "Проблема" not in html and "Claims by property" not in html
    assert "Введение" in html and "&lt;b&gt;" in html and "c1 problem" in html
    assert "<h3>caution</h3>" in html
    assert "<li>1. Hedging</li>" not in html[html.index('class="chapter"'):]
    assert "Statistics" in html and ">Total<" in html


def render_paragraph(text, claims, labels=RU):
    return ClaimPagesRenderer().render(
        [ReportChapter(ChapterName("A"), [ReportParagraph(ParagraphID(1), text, claims)])],
        labels,
    )


@pytest.mark.parametrize("labels, expected", [
    (RU, ["<h3>Грамотность</h3>", "<h3>unknown</h3>"]),
    (EN, ["<h3>literacy</h3>"]),
])
def test_names_fallback(labels, expected):
    types = [{"number": 2, "name": "Incorrect government"}, {"number": "99", "name": "Odd"}, {"name": "Bare"}]
    claims = {
        AgentDefinitionID("literacy"): [claim(types=types)],
        AgentDefinitionID("unknown"): [claim()],
    }

    html = render_paragraph("t", claims, labels)

    assert all(part in html for part in expected)


def test_claim_pages_omit_types():
    types = [
        {"number": 2, "name": "Incorrect government"},
        {"number": "99", "name": "Odd"},
        {"name": "Bare"},
    ]
    claims = {
        AgentDefinitionID("literacy"): [claim(types=types)],
        AgentDefinitionID("unknown"): [claim()],
    }

    html = render_paragraph("t", claims)

    assert "Типы" not in html and "Types" not in html
    assert 'ul class="types"' not in html
    assert all(absent not in html for absent in [
        "Incorrect government", "Нарушение управления", "Odd", "Bare",
    ])
    assert "<h3>Грамотность</h3>" in html


def test_quote_highlights():
    text = "a <b> & c d e"
    claims = {
        AgentDefinitionID("caution"): [
            claim(quote="<b> &"), claim(quote="b"), claim(quote="zzz")
        ],
        AgentDefinitionID("literacy"): [
            claim(quote="& c"), claim(quote="e"), claim(problem="p")
        ],
    }

    html = render_paragraph(text, claims)
    paragraph_text = re.search(r'<p class="text">(.*?)</p>', html).group(1)

    assert 'a <mark>&lt;b&gt; &amp; c</mark> d <mark>e</mark><span id="paragraph-1-1-text-end"></span>' in html
    assert html.count("<mark>") == 2 and re.sub(r"<[^>]+>", "", paragraph_text) == escape(text)
    assert '<blockquote class="quote">&lt;b&gt; &amp;</blockquote>' in html


def test_corrections_printing():
    with_corrections = claim(
        quote="src quote",
        problem="p",
        corrections=["a", "b <i>"],
    )
    html_ru = render_paragraph("t", {AgentDefinitionID("caution"): [with_corrections]})
    assert "Корректировки" in html_ru
    assert 'ul class="corrections"' in html_ru
    assert "<li>a</li>" in html_ru and "<li>b &lt;i&gt;</li>" in html_ru
    assert html_ru.index("src quote") < html_ru.index("Корректировки")

    html_en = render_paragraph(
        "t", {AgentDefinitionID("caution"): [with_corrections]}, EN,
    )
    assert "Corrections" in html_en and "Корректировки" not in html_en

    def html_for(**fields):
        c = claim(quote="q", problem="p", **fields)
        return render_paragraph("t", {AgentDefinitionID("caution"): [c]})

    assert "Корректировки" not in html_for(corrections=[])
    assert "Корректировки" not in html_for()
    assert "Корректировки" not in html_for(corrections="x")
    mixed = html_for(corrections=[1, None, "only"])
    assert "Корректировки" in mixed and mixed.count("<li>") == 1 and "<li>only</li>" in mixed


def test_empty_report(tmp_path):
    html = printer.html(load_report(make_run_dir(tmp_path, [("A", ["a"])], [])), RU)

    assert '<p class="total-claims"><span class="label">Всего претензий</span> 0</p>' in html
    assert "<strong>" not in html
    assert 'class="chapter"' not in html and "Претензии по свойствам" not in html
    assert html.count('class="zero"') == 67 and html.count('class="total zero"') == 7
    assert html.count('class="absent"') == 38


def test_statistics_grid():
    caution = [claim(types=[{"number": "1"}, {"number": "2"}]), claim(types=[{"number": "1"}, {"name": "Bare"}]), claim()]
    odd = [claim(types=[{"number": "15", "name": "Fifteen <b>"}, {"number": "x"}])]
    chapters = [
        ReportChapter(
            ChapterName("A"),
            [ReportParagraph(
                ParagraphID(1), "t",
                {AgentDefinitionID("caution"): caution[:2]},
            )],
        ),
        ReportChapter(
            ChapterName("B"),
            [ReportParagraph(
                ParagraphID(2), "t",
                {
                    AgentDefinitionID("caution"): caution[2:],
                    AgentDefinitionID("Odd<x>"): odd,
                },
            )],
        ),
    ]

    html = StatisticsPageRenderer().render(chapters, RU)

    def cells(name):
        row = re.search(rf'scope="row">{name}</th>(.*?)</tr>', html).group(1)
        return re.findall(r"<td[^>]*>\d*</td>", row)

    caution_cells, odd_cells = cells("Осторожность выводов"), cells("Odd&lt;x&gt;")
    header = re.search(r"<thead>(.*?)</thead>", html).group(1)
    assert re.findall(r"<th>(\w*)</th>", header) == ["", *map(str, range(1, 16)), "x", "Всего"]
    assert '<p class="total-claims"><span class="label">Всего претензий</span> 4</p>' in html
    assert "<strong>" not in html and "Bare" not in html
    assert caution_cells[:3] == ["<td>2</td>", "<td>1</td>", '<td class="zero">0</td>']
    assert caution_cells[14:] == ['<td class="absent"></td>'] * 2 + ['<td class="total">3</td>']
    assert odd_cells[0] == '<td class="absent"></td>'
    assert odd_cells[14:] == ["<td>1</td>", "<td>1</td>", '<td class="total">1</td>']
    assert "<li>15. Fifteen &lt;b&gt;</li>" in html and "<li>x</li>" in html


def test_statistics_page_layout():
    names = CATALOG.names("ru")
    claims = {
        property_id: [
            claim(types=[{"number": number.value} for number in names.numbers(property_id)])
        ] * 100
        for property_id in names.property_ids()
    }
    chapters = [
        ReportChapter(
            ChapterName("A"),
            [ReportParagraph(ParagraphID(1), "t", claims)],
        )
    ]
    html = ('<div class="ai-reviewer-report">' + TitlePageRenderer().render(chapters, RU)
            + StatisticsPageRenderer().render(chapters, RU) + "</div>")

    pages = PdfRenderer(STYLESHEET).document(html, printer.css()).pages
    texts = [box.text for box in pages[-1]._page_box.descendants() if hasattr(box, "text")]

    assert len(pages) == 2 and texts.count("Статистика") == 2 and "14. Неясная отсылка" in texts


@pytest.mark.parametrize("case, error_type", [
    ("no report", RunDirReadError),
    ("report is object", ReportFormatError),
    ("paragraph missing", ReportFormatError),
])
def test_errors(tmp_path, case, error_type):
    run_dir = make_run_dir(tmp_path, [("A", ["a"])], [{"chapter": "A", "claims": [{"paragraph": 1}]}])
    if case == "no report":
        (run_dir / "report.json").unlink()
    elif case == "report is object":
        (run_dir / "report.json").write_text("{}", encoding="utf-8")
    else:
        (run_dir / "report.json").write_text(json.dumps([{"chapter": "A", "claims": [{"paragraph": 2}]}]), encoding="utf-8")

    with pytest.raises(error_type):
        load_report(run_dir)


def test_css():
    css = printer.css()

    assert "#fbc847" in css and "#393939" in css and "string(heading)" in css and "•" not in css
    fonts = re.findall(r"url\((fonts/[^)]+)\)", css)
    assert fonts and all((STYLESHEET.parent / font).is_file() for font in fonts)


def test_claim_pages_styles():
    css = printer.css()
    root = re.search(r"\.ai-reviewer-report \{([^}]+)\}", css).group(1)
    text = re.search(r"\.paragraph-text \.text \{([^}]+)\}", css).group(1)
    claims = re.search(r"\.claims \{([^}]+)\}", css).group(1)
    claim = re.search(r"\.ai-reviewer-report \.claim \{([^}]+)\}", css).group(1)
    sibling = re.search(r"\.paragraph \+ \.paragraph \{([^}]+)\}", css).group(1)

    assert "--size-body: 10pt;" in root
    assert "11.5pt" not in css and "6.5pt" not in css and "color: black" not in css
    assert "text-align: justify;" in text
    assert "columns: 2;" in claims and "column-fill: auto;" in claims
    assert "break-before: page;" in sibling
    assert "break-inside" not in claim
    assert "display: table" not in css
    assert "border-top" not in claim
    assert len(css.splitlines()) < 267
    assert css.count("@top-left { background: none; content: none }") == 1


def test_pdf(tmp_path):
    html = printer.html(sample_report(tmp_path), RU)

    assert printer.pdf(html, printer.css()).startswith(b"%PDF-")


def test_builds_report_pdf_from_fixture(tmp_path):
    run_dir = RunDir(copy_fixture_run_dir(tmp_path))
    report = ReportFactory().from_json(
        run_dir.read_report_text(), run_dir.read_article()
    )
    report.write(WriteStrategyFactory().printed(printer, RU, run_dir.path))

    pdf_path = run_dir.path / "report.pdf"
    pdf_bytes = pdf_path.read_bytes()
    assert pdf_path.is_file() and pdf_bytes.startswith(b"%PDF-") and len(pdf_bytes) > 0
    FIXTURE_PDF.write_bytes(pdf_bytes)

    text = laid_out_text(
        (run_dir.path / "report.html").read_text(encoding="utf-8"),
        (run_dir.path / "report.css").read_text(encoding="utf-8"),
    )
    assert "безусловно, является наиболее эффективным подходом" in text
    assert "Гипотеза подана как установленный факт." in text
    assert "Исследователи давно доказали" in text
    assert "Описание параметров установки стоит послерезультатов измерений." in text
    assert "Корректировки" in text
    assert "может рассматриваться как эффективный" in text
    assert "Перед изложением результатов следует" in text
    assert "VSRT" in text and "09.10.2026" in text and "Всего претензий 3" in text


def make_chapter(name, sizes):
    return ReportChapter(ChapterName(name), [ReportParagraph(
        ParagraphID(n), "\n".join(f"line {n}.{i}" for i in range(lines)),
        {
            AgentDefinitionID("caution"): [
                claim(quote=f"line {n}.0", problem=f"problem {n}.{i} " * 6)
                for i in range(claims)
            ]
        },
    ) for n, (lines, claims) in enumerate(sizes, start=1)])


def _column_xs(claims, prefix):
    html = (
        '<div class="ai-reviewer-report">'
        + render_paragraph("source text", claims)
        + "</div>"
    )
    page = laid_out_pages(html)[0]
    return [
        (box.position_x, box.text)
        for box in page._page_box.descendants()
        if getattr(box, "text", None) and prefix in box.text
    ]


def test_claims_layout_two_columns():
    overflow = _column_xs(
        {AgentDefinitionID("caution"): [
            claim(problem=f"COL{i} " + "word " * 80) for i in range(8)
        ]},
        "COL",
    )
    left, right = min(x for x, _ in overflow), max(x for x, _ in overflow)
    assert right - left > 100

    short = _column_xs(
        {AgentDefinitionID("caution"): [claim(problem=f"COL{i}") for i in range(2)]},
        "COL",
    )
    assert short and max(x for x, _ in short) - min(x for x, _ in short) < 1
    assert abs(short[0][0] - left) < 1

    split = _column_xs(
        {AgentDefinitionID("caution"): [
            claim(problem="START " + "word " * 400 + " ENDMARK")
        ]},
        "word",
    )
    start_x = next(x for x, text in split if text.startswith("START"))
    end_x = next(x for x, text in split if "ENDMARK" in text)
    assert abs(start_x - left) < 1 and abs(end_x - right) < 1


def test_paragraph_page_breaks():
    thin = ReportChapter(ChapterName("Thin"), [ReportParagraph(
        ParagraphID(1),
        "\n".join(f"thin {i}" for i in range(36)),
        {AgentDefinitionID("caution"): [
            claim(problem="STRIP " + "word " * 400 + " TAIL")
        ]},
    )])
    chapters = [
        make_chapter("A", [(10, 1), (3, 2), (80, 1), (3, 15)]),
        make_chapter("B", [(5, 1)]),
        thin,
    ]
    html = (
        '<div class="ai-reviewer-report">'
        + ClaimPagesRenderer().render(chapters, RU)
        + "</div>"
    )
    pages = laid_out_pages(html)

    def block(chapter, position):
        return f"paragraph-{chapter}-{position}"

    def heading_y(page, name):
        for box in page._page_box.descendants():
            tag = getattr(box, "element_tag", None)
            if tag == "h2" and getattr(box, "text", None) == name:
                return box.position_y

    first, last = {}, {}
    for chapter, position in ((1, 1), (1, 2), (1, 3), (1, 4), (2, 1), (3, 1)):
        name = block(chapter, position)
        first[name], last[name] = anchor_pages(pages, name)

    p11, p12, p13, p14 = (block(1, n) for n in range(1, 5))
    p21 = block(2, 1)
    assert heading_y(pages[first[p11]], "A") < pages[first[p11]].anchors[p11][1]
    assert heading_y(pages[first[p21]], "B") < pages[first[p21]].anchors[p21][1]
    assert first[p12] > last[p11] and first[p13] > last[p12]
    assert first[p14] > last[p13] and first[p21] > last[p14]

    start, end = first[p13], anchor_pages(pages, p13 + "-text-end")[0]
    assert end > start
    for index in range(start, end):
        assert not any("problem 3." in text for text in page_texts(pages[index]))
    assert any("problem 3." in text for text in page_texts(pages[end]))

    after = last[p14]
    texts = page_texts(pages[after])
    assert after > anchor_pages(pages, p14 + "-text-end")[0]
    assert f"{RU.paragraph} 4" not in texts
    assert "line 4.1" not in texts and "line 4.2" not in texts

    strip, strip_end = block(3, 1), block(3, 1) + "-text-end"
    end_page = pages[anchor_pages(pages, strip_end)[0]]
    assert any("STRIP" in text for text in page_texts(end_page))
    assert last[strip] > anchor_pages(pages, strip_end)[0]
    later = page_texts(pages[last[strip]])
    assert any("TAIL" in text for text in later)
    assert not any(text.startswith("thin ") for text in later)
    assert f"{RU.paragraph} 1" not in later


class _PrinterStub:
    def html(self, chapters, labels):
        return "<p>ж</p>"

    def css(self):
        return "/* ж */"

    def pdf(self, html, css):
        return b"%PDF-x"


def test_printed_strategy_writes_files(tmp_path):
    run_dir = RunDir(make_run_dir(tmp_path, [("A", ["a"])], []))
    report = ReportFactory().from_json(
        run_dir.read_report_text(), run_dir.read_article()
    )
    stub = _PrinterStub()
    strategies = WriteStrategyFactory()
    report.write(strategies.printed(stub, RU, run_dir.path))
    report.write(strategies.printed(stub, RU, run_dir.path))

    assert (run_dir.path / "report.html").read_text(encoding="utf-8") == "<p>ж</p>"
    assert (run_dir.path / "report.css").read_text(encoding="utf-8") == "/* ж */"
    assert (run_dir.path / "report.pdf").read_bytes() == b"%PDF-x"


def test_writer_saves_and_overwrites(tmp_path):
    for mark in ["old", "new"]:
        RunDirWriter().write_printed(tmp_path, PrintedReport(f"<p>{mark} ж</p>", f"/* {mark} */", f"%PDF-{mark}".encode()))

    assert (tmp_path / "report.html").read_text(encoding="utf-8") == "<p>new ж</p>"
    assert (tmp_path / "report.css").read_text(encoding="utf-8") == "/* new */"
    assert (tmp_path / "report.pdf").read_bytes() == b"%PDF-new"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["report.css", "report.html", "report.pdf"]

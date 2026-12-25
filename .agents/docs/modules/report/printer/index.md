Prints the report as an HTML fragment, a CSS stylesheet, and a PDF.

- [labels](labels/index.md) — Labels of the printed report in one language, with property names.
- [statistics](statistics/index.md) — Renders the claim statistics page of the printed report.
- [pdf](pdf/index.md) — Renders the printed report as a PDF.

- [claim_pages.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/report/printer/claim_pages.py) — Render the chapters of the printed report with their claims as HTML.
- [errors.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/report/printer/errors.py) — Failures when the bundled `report.css` cannot be read.
- [printer.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/report/printer/printer.py) — Print the report as HTML, CSS, and PDF; reads and writes no files.
- [title_page.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/report/printer/title_page.py) — Render the title page of the printed report as HTML.

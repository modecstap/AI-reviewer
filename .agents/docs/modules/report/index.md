Builds the report and owns the `report.json` format.

- [printer](printer/index.md) — Prints the report as an HTML fragment, a CSS stylesheet, and a PDF.
- [writing](writing/index.md) — Write strategies for a report document.

- [builder.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/builder.py) — Group property claims by chapter, paragraph, and property.
- [document.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/document.py) — In-memory document of one review run.
- [entities.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/entities.py) — Chapter and paragraph of the in-memory report.
- [errors.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/errors.py) — Failures when the report cannot be built or printed.
- [factory.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/factory.py) — Build a report from claims or from `report.json` text.
- [json_format.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/report/json_format.py) — Write and read the `report.json` format.

Splits a `.docx` into chapters.

- [article_parser.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/splitter/article_parser.py) — Read an article `.docx` and split its body into chapters.
- [block.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/splitter/block.py) — A non-empty top-level body element: a paragraph or a table.
- [docx_xml.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/splitter/docx_xml.py) — Queries over the raw WordprocessingML tree of a document body.
- [errors.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/splitter/errors.py) — Failures when the article cannot be read or is invalid.
- [heading_detector.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/splitter/heading_detector.py) — Decide whether a paragraph is a chapter heading.

Reviews an academic `.docx`: parallel agents check academic-writing properties, then findings merge into a per-paragraph report.

- [cmd](cmd/index.md) — Process entry points for the CLI review and the HTTP server.
- [messages](messages/index.md) — In-process `Message` hierarchy, `Broker` port, and in-memory broker.
- [review](review/index.md) — Composition root (`ReviewRun`): coordinator, handlers, requirements and facts; in-process message graph for one review.
- [article](article/index.md) — `Chapter` and the `article.txt` format.
- [splitter](splitter/index.md) — Splits a `.docx` into chapters.
- [catalog](catalog/index.md) — Reads project `properties/`: agent definitions, type numbers, and translations.
- [claims](claims/index.md) — `Claim` and the `<property>.json` parser.
- [brief](brief/index.md) — Review prompt from `AgentDefinition` and a `RunDir` handle.
- [ai_pool](ai_pool/index.md) — Abstract agent and parallel `execute`; `cursor/` factory builds one Cursor agent per id (shared bridge, `CURSOR_API_KEY`).
- [report](report/index.md) — Builds the report and owns the `report.json` format.
- [run_dir](run_dir/index.md) — `RunDir` session, numbering, `PropertyFile`, reading run-dir files, and atomic write of `article.txt`.
- [users](users/index.md) — Accounts: register, login, confirm, password reset; PostgreSQL store, SMTP, access JWTs; `User` id/name for review ownership.
- [http](http/index.md) — FastAPI transport: auth routes, verified Bearer `User`, in-memory `review_id`, live registry, and routes.

- [main.py](../../../ai_reviewer/ai_reviewer/ai_reviewer/main.py) — Compatibility shim to `ai_reviewer.cmd.review`.
- [errors.py](../../../ai_reviewer/ai_reviewer/ai_reviewer/errors.py) — `ReviewError`, base of expected fatal review failures.

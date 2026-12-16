# AI-reviewer

API server that reviews an academic article (`.docx`): parallel AI agents check it against academic-writing properties, then their findings are merged into a per-paragraph report.

## Commands

Python ≥ 3.12; run from repo root.

- Install: `pip install -e .[dev]`
- Test: `python -m pytest`
- Review an article: `python -m ai_reviewer.cmd.review <article.docx> <output_dir>` (alias `python -m ai_reviewer.main`) — splits the article, runs the agents of every property in `./properties` in a new run dir `<output_dir>/<N>/`, writes `report.json` and the printed files there; needs `CURSOR_API_KEY`.
- HTTP review server: `python -m ai_reviewer.cmd.http` (alias `python -m ai_reviewer.http`) — FastAPI on `127.0.0.1:8000` (`--host` / `--port`); `/auth` register, confirm, login (HS256 access JWT, 12 hours); review routes verify JWT signature and `exp` and require a confirmed user (`sub` is the stored user id); `POST /reviews` with `Authorization: Bearer <jwt>` and a `.docx` upload, WebSocket `/reviews/{id}/events`, `GET` of the four report files; needs `CURSOR_API_KEY` when a review runs, the HTTP env vars in README Configuration, and optional `AI_REVIEWER_OUTPUT_DIR` (default `output`); writes `<root>/<user_id>/<N>/` with the same artifacts as a CLI run.
- PDF needs Pango (Windows): install MSYS2, run `pacman -S mingw-w64-ucrt-x86_64-pango` in the UCRT64 shell, set `WEASYPRINT_DLL_DIRECTORIES=C:\msys64\ucrt64\bin`.

## Layout

- `ai_reviewer/cmd/` — process entry points: `review.py` (CLI), `http.py` (Uvicorn server).
- `ai_reviewer/main.py` — compatibility shim → `ai_reviewer.cmd.review`.
- `ai_reviewer/errors.py` — `ReviewError`, base of expected fatal review failures.
- `ai_reviewer/messages/` — `Message` hierarchy, `Broker` port, in-memory broker; transport only, no review pipeline types.
- `ai_reviewer/review/` — composition root (`ReviewRun`): coordinator, handlers, requirements and facts; in-process message graph for one review.
- `ai_reviewer/article/` — `Chapter` and the `article.txt` format.
- `ai_reviewer/splitter/` — `.docx` → chapters.
- `ai_reviewer/properties/` — catalog of `properties/`: agent definitions, type numbers, translations.
- `ai_reviewer/claims/` — `Claim` and the `<property>.json` parser.
- `ai_reviewer/brief/` — review prompt from `AgentDefinition` and a `RunDir` handle.
- `ai_reviewer/ai_pool/` — abstract agent and parallel `execute`; `cursor/` factory builds one Cursor agent per id (shared bridge, `CURSOR_API_KEY`). No prompt assembly, no claims parse, no numbered run dir.
- `ai_reviewer/report/` — builds the report and owns the `report.json` format; `printer/` renders it as HTML/CSS/PDF.
- `ai_reviewer/run_dir/` — `RunDir` session, numbering, `PropertyFile`, reading and writing `report.json` and the printed files.
- `ai_reviewer/users/` — accounts: register, login, confirm, password reset; PostgreSQL store, SMTP, access JWTs; `User` id/name for review ownership.
- `ai_reviewer/http/` — FastAPI transport: auth routes, verified Bearer `User`, in-memory `review_id`, live registry, routes; `__main__.py` shims to `ai_reviewer.cmd.http`.
- `tests/` — pytest tests; `tests/data/` — sample articles.
- `properties/<property>/instruction.md` — prompt for the review agent of that property; `reference.md` — required criteria handbook: Definition, Assessment questions, numbered type titles under Violation types (including Other). Not per-type examples or fix recipes. One dir per property; the dir name is the property id: `<output_dir>/<N>/<id>.json`, the `report.json` key and the key in `properties/translation/<lang>.json`. `translation/` is not a property.
- `.agents/docs/` — agent-facing docs (index below).

## Docs

- [purpose.md](.agents/docs/purpose.md) — read when touching the API, the per-article file layout, or the `<output_dir>/<N>/*.json` / `report.json` formats.
- [onboarding.md](.agents/docs/onboarding.md) — read when wiring a new agent, adding a skill, or changing this agent setup.
- [python-guide.md](.agents/docs/python-guide.md) — read when writing or changing Python code.
- [commits.md](.agents/docs/commits.md) — read when writing a commit message.
- [Structure reference](.agents/docs/heuristics/structure-reference.md) — required shape of modules, files, names, and module dependencies
- [Structure how-to](.agents/docs/heuristics/structure-howto.md) — read when adding a file or module, naming, adding a dependency, or extracting shared code

## Plans

Save plans to `.agents/plans/` (gitignored).

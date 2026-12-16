# AI-reviewer

AI-reviewer is a command-line tool that reviews an academic article in `.docx` format with AI agents. Each agent checks the article against one academic-writing property, such as conciseness or literacy. The tool merges the findings into a per-paragraph report, so problems with academic style are easy to find and fix before publication. It is for authors of academic articles and for reviewers and editors who check articles before publication.

## Contents

- [About](#about)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Installation](#installation)
- [Running](#running)
- [Usage](#usage)
- [Project structure](#project-structure)
- [Configuration](#configuration)
- [Testing](#testing)
- [Roadmap](#roadmap)
- [License](#license)

## About

AI-reviewer takes an academic article (`.docx`) and splits it into chapters and paragraphs. Then it runs AI agents in parallel, one per academic-writing property. Each agent reads the article and writes its claims: a quote from the text, the violation types, a description of the problem, and suggested corrections. When all agents finish, the tool merges their claims into one report, grouped by chapter and paragraph, and prints it as HTML and PDF.

The project ships as a CLI and an HTTP API on FastAPI. The full spec of the file formats is in [.agents/docs/purpose.md](.agents/docs/purpose.md) (in Russian).

## Features

- Splits a `.docx` article into chapters and paragraphs.
- Runs one AI agent per property, all in parallel.
- Checks seven properties: `caution`, `conciseness`, `consistency`, `correctness`, `impersonality`, `literacy`, `structure`.
- Writes each run to a new numbered run dir `<output_dir>/<N>/`, so earlier runs are kept.
- Builds `report.json`: claims of all properties, grouped by chapter and paragraph.
- Prints the report as `report.html`, `report.css` and `report.pdf`, with a title page, a statistics page and a page per chapter with its claims.
- Prints the report in Russian.
- HTTP API: register, confirm email, and log in for an access JWT; upload a `.docx` with that token, stream events over WebSocket, download the report files when the review completes.

## Tech stack

- Python ≥ 3.12
- [python-docx](https://python-docx.readthedocs.io/) — reads the `.docx` article.
- [Cursor SDK](https://pypi.org/project/cursor-sdk/) (`cursor-sdk`) — runs the review agents on the `composer-2.5` model.
- [WeasyPrint](https://weasyprint.org/) with Pango — renders the PDF report.
- [FastAPI](https://fastapi.tiangolo.com/) and [Uvicorn](https://www.uvicorn.org/) — HTTP review API (`python -m ai_reviewer.cmd.http`).
- [pytest](https://pytest.org/) — tests.

## Installation

1. Clone the repo and go to its root:

   ```sh
   git clone https://github.com/modecstap/AI-reviewer.git
   cd AI-reviewer
   ```

2. Install the dependencies:

   ```sh
   pip install -r requirements.txt
   ```

3. On Windows, install Pango for WeasyPrint:

   1. Install [MSYS2](https://www.msys2.org/).
   2. In the MSYS2 UCRT64 shell, run:

      ```sh
      pacman -S mingw-w64-ucrt-x86_64-pango
      ```

   3. Set the environment variable `WEASYPRINT_DLL_DIRECTORIES=C:\msys64\ucrt64\bin`.

## Running

Set `CURSOR_API_KEY` and run the CLI from the repo root:

```sh
python -m ai_reviewer.cmd.review <article.docx> <output_dir>
```

- `<article.docx>` — path to the article.
- `<output_dir>` — dir for the numbered run dirs; the run writes to a new `<output_dir>/<N>/`.

Run the command from the repo root: the CLI reads `properties/` relative to the working directory.

On success, the CLI prints the path of the new run dir and exits with code `0`. On an expected failure, it prints `error: <message>` to stderr and exits with code `1`.

### HTTP API

Apply the database schema once (from the repo root, with `AI_REVIEWER_DATABASE_URL` set):

```sh
alembic upgrade head
```

Set the HTTP environment variables (see [Configuration](#configuration)), `CURSOR_API_KEY`, and start the server (default `127.0.0.1:8000`):

```sh
python -m ai_reviewer.cmd.http
```

Optional flags: `--host`, `--port`. The process refuses to start if any required HTTP variable is missing.

**Accounts.** `POST /auth/register` with JSON `email`, `password`, and `name` returns `201` `{"id": "<user_id>"}`; the user is unconfirmed until they follow the link in the confirmation email. Confirm with `GET /auth/confirm?token=...` or `POST /auth/confirm` with `{"token": "..."}` (`204`). `POST /auth/login` with `email` and `password` returns `200` `{"token": "<jwt>"}` — an HS256 access JWT (12 hours); `sub` is the stored user id. Reset a password with `POST /auth/forgot-password` and `POST /auth/reset-password`.

**Reviews.** Send `Authorization: Bearer <jwt>` on review routes and the WebSocket; the server verifies the JWT signature and `exp` and requires a confirmed user. Upload a `.docx` with `POST /reviews` (multipart field `article`) to get `{ "id": "<review_id>" }`. Connect to `WebSocket /reviews/{id}/events` for pipeline facts as JSON. After the review completes, download `report.json`, `report.html`, `report.css`, and `report.pdf` from `GET /reviews/{id}/files/...`.

Run files are written under `<output_root>/<user_id>/<N>/`, where `output_root` is `AI_REVIEWER_OUTPUT_DIR` or `output`. Each numbered run dir has the same files as a CLI run (see [Usage](#usage)).

## Usage

Each run creates a new run dir `<output_dir>/<N>/`. `<N>` is the largest existing number plus 1; the first run is `1`. The run dir holds:

- `article.txt` — the marked-up article text given to the agents.
- `<property>.json` — claims of one property, for example `caution.json`. Only agents that finished successfully write a file.
- `report.json` — the final report: claims of all properties, grouped by chapter and paragraph.
- `report.html` — the printed report as an HTML fragment.
- `report.css` — styles of `report.html`.
- `report.pdf` — the printed report as PDF.

The PDF has these pages:

1. Title page: VSRT, AI-Reviewer and the creation date.
2. Statistics page: the total number of claims and a table of claims per property and violation type, with a legend of type names.
3. One or more pages per chapter: each paragraph starts on a new page (the first stays under the chapter heading); paragraph text is full width above two columns of claims filled left to right; claim quotes in the source text are highlighted.

The full spec of all run dir files is in [.agents/docs/purpose.md](.agents/docs/purpose.md) (in Russian).

## Project structure

```text
ai_reviewer/            Python package
  main.py               thin CLI: argparse, ReviewError, prints the run dir
  errors.py             ReviewError: base of expected fatal review failures
  review/               one run: catalog → article markup → agents → report.json → HTML/CSS/PDF
  article/              Chapter and the article.txt format
  splitter/             .docx to chapters
  properties/           catalog of properties/: agent definitions, type numbers, translations
  claims/               Claim and the <property>.json parser
  ai_pool/              AIPool: runs one agent per property in parallel in a new run dir
    cursor/             Cursor SDK adapter
  report/               builds the report and owns the report.json format
    printer/            renders the report as HTML/CSS/PDF
  run_dir/              run dir files: numbering, reading, writing
  users/                accounts: PostgreSQL store, SMTP, HS256 access tokens
  http/                 FastAPI transport: auth and review routes, in-memory reviews
properties/             one dir per property
  <property>/
    instruction.md      prompt for the review agent of the property
    reference.md        criteria handbook: Definition, Assessment questions, numbered type titles under Violation types (including Other). Not per-type examples or fix recipes
  IO-structure.md       shared input/output contract of all agents
  translation/          property and type names per language (not a property)
tests/                  pytest tests
.agents/docs/           agent-facing docs
```

More docs:

- [AGENTS.md](AGENTS.md) — layout, commands and doc index for AI coding agents.
- [.agents/docs/onboarding.md](.agents/docs/onboarding.md) — how the AI coding agent setup works.
- [.agents/docs/purpose.md](.agents/docs/purpose.md) — spec of the run dir and report formats.

## Configuration

Environment variables:

- `CURSOR_API_KEY` — required for a review run. The Cursor SDK uses it to run the agents. The run fails when it is not set or blank. The CLI needs only this variable (plus optional Windows Pango settings).
- `AI_REVIEWER_OUTPUT_DIR` — HTTP only, optional. Root directory for review output (default `output`, cwd-relative). Each authenticated user gets `<root>/<user_id>/<N>/`.
- `AI_REVIEWER_DATABASE_URL` — HTTP only, required. SQLAlchemy URL for PostgreSQL, for example `postgresql+psycopg://user:pass@localhost:5432/ai_reviewer`. Used by the server and by `alembic upgrade head`; the HTTP process does not create tables on startup.
- `AI_REVIEWER_JWT_SECRET` — HTTP only, required. Secret for HS256 access JWTs issued at login.
- `AI_REVIEWER_PUBLIC_URL` — HTTP only, required. Public base URL of the API with no trailing slash; used in confirmation email links.
- `AI_REVIEWER_SMTP_HOST`, `AI_REVIEWER_SMTP_PORT`, `AI_REVIEWER_SMTP_USERNAME`, `AI_REVIEWER_SMTP_PASSWORD`, `AI_REVIEWER_SMTP_FROM` — HTTP only, required. Outbound mail for registration and password reset; the server connects with STARTTLS on each send.
- `WEASYPRINT_DLL_DIRECTORIES` — Windows only. Path to the Pango DLLs for the PDF, for example `C:\msys64\ucrt64\bin`.

The HTTP process exits at startup with `error: missing …` if any required HTTP variable above is absent or blank (after trimming whitespace where applicable).

Other settings:

- The model is hard-coded as `MODEL` in `ai_reviewer/review/run.py` (`composer-2.5`). Edit it there to use another model.
- The CLI and HTTP server read `properties/` relative to the working directory, so start them from the repo root.

To add a property:

1. Create `properties/<id>/`. The dir name is the property id, used in `<id>.json` and as the key in `report.json`.
2. Add `instruction.md` — the prompt for the review agent. Follow the shared contract in [properties/IO-structure.md](properties/IO-structure.md).
3. Add `reference.md` — the criteria handbook. List violation types as `### N.` headings under `## Violation types`; `N` is the type number. Headings are titles only (no per-type body). The last type is Other.
4. Optional: add Russian names of the property and its types to `properties/translation/ru.json`. Without a translation, the report prints the original name.

Every subdir of `properties/` with both `instruction.md` and `reference.md` is a property, except `translation/`.

## Testing

Run the tests from the repo root:

```sh
python -m pytest
```

The tests need no real `CURSOR_API_KEY`. The PDF tests run WeasyPrint, so they need Pango (see [Installation](#installation)). CLI and report tests need no database.

Auth and HTTP review tests need PostgreSQL: set `AI_REVIEWER_TEST_DATABASE_URL` (for example `postgresql+psycopg://ai_reviewer:ai_reviewer@localhost:5432/ai_reviewer_test`). Pytest runs Alembic migrations on that database and truncates the `users` table between tests. The HTTP server never reads the test URL.

## Roadmap

- A choice of the report print language: English labels exist, but the CLI and HTTP server print only in Russian.

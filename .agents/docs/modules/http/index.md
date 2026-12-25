FastAPI transport: auth routes, verified Bearer `User`, in-memory `review_id`, live registry, and routes.

- [accounts.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/accounts.py) — HTTP routes for account registration, login, and password reset.
- [api.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/api.py) — HTTP and WebSocket routes for live reviews.
- [app.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/app.py) — FastAPI application factory for the HTTP review transport.
- [auth.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/auth.py) — Resolve the caller from a verified Bearer JWT.
- [events.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/events.py) — WebSocket JSON for pipeline facts.
- [live.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/live.py) — In-memory review runs, fact buffering, and socket fan-out.
- [openapi.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/openapi.py) — OpenAPI extensions for routes FastAPI does not document.
- [__main__.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/http/__main__.py) — Compatibility shim to `ai_reviewer.cmd.http`.

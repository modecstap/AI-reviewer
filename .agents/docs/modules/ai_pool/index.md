Abstract agent and parallel `execute`; `cursor/` factory builds one Cursor agent per id (shared bridge, `CURSOR_API_KEY`). No prompt assembly, no claims parse, no numbered run dir.

- [cursor](cursor/index.md) — Cursor SDK adapter that builds agents sharing one Cursor bridge.

- [agent.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/agent.py) — Review agent port: a ready prompt and its own workspace.
- [errors.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/errors.py) — Pool errors for duplicate agents, empty pools, and start failures.
- [pool.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/pool.py) — Pool of review agents run together in parallel.
- [registry.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/registry.py) — Registered review agents in registration order.
- [result.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/result.py) — Status of every agent by id from one `execute`.
- [status.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_pool/status.py) — Outcome of one agent; `reason` explains a failure.

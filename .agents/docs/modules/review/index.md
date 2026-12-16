Composition root (`ReviewRun`): coordinator, handlers, requirements and facts; in-process message graph for one review.

- [handlers](handlers/index.md) — Requirement handlers for the review pipeline steps.

- [coordinator.py](../../../../ai_reviewer/review/coordinator.py) — Preflight and the three-step requirement saga for one review.
- [facts.py](../../../../ai_reviewer/review/facts.py) — Pipeline facts published during one review.
- [outcome.py](../../../../ai_reviewer/review/outcome.py) — Successful review path exposed to the CLI after the run completes.
- [requirements.py](../../../../ai_reviewer/review/requirements.py) — Pipeline requirements for one review.
- [run.py](../../../../ai_reviewer/review/run.py) — Wire the in-process review message graph for one session.
- [run_log.py](../../../../ai_reviewer/review/run_log.py) — Log subscriber for pipeline facts.

Requirement handlers for the review pipeline steps.

- [accept.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/accept.py) — Accept agent property files after the pool finishes.
- [build.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/build.py) — Build the in-memory report from the run dir.
- [launch.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/launch.py) — Build prompts, run the parallel pool, and publish agent facts.
- [prepare.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/prepare.py) — Split the docx and create the numbered run dir.
- [print_report.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/print_report.py) — Write printed report files from the built report.
- [publishing_agent.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/publishing_agent.py) — Wrap a review agent so pool runs publish agent facts.
- [write_json.py](../../../../../ai_reviewer/ai_reviewer/ai_reviewer/ai_reviewer/review/handlers/write_json.py) — Write ``report.json`` from the built report.
Requirement handlers for the review pipeline steps.

- [assemble.py](../../../../../ai_reviewer/review/handlers/assemble.py) — Accept agent outputs, build the report, and write json and printed files.
- [launch.py](../../../../../ai_reviewer/review/handlers/launch.py) — Build prompts, run the parallel pool, and publish agent facts.
- [prepare.py](../../../../../ai_reviewer/review/handlers/prepare.py) — Split the docx and create the numbered run dir.
- [publishing_agent.py](../../../../../ai_reviewer/review/handlers/publishing_agent.py) — Wrap a review agent so pool runs publish agent facts.

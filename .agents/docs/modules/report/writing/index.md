Write strategies for a report document; output file names come from [`run_dir/files.py`](../../../../../ai_reviewer/run_dir/files.py).

- [factory.py](../../../../../ai_reviewer/report/writing/factory.py) — Build write strategies using those file-name constants.
- [json_strategy.py](../../../../../ai_reviewer/report/writing/json_strategy.py) — Write a report as `report.json` via [`AtomicFile`](../../../../../ai_reviewer/run_dir/atomic_file.py).
- [printed_strategy.py](../../../../../ai_reviewer/report/writing/printed_strategy.py) — Write a report as HTML, CSS, and PDF in a run dir via [`AtomicFile`](../../../../../ai_reviewer/run_dir/atomic_file.py).
- [strategy.py](../../../../../ai_reviewer/report/writing/strategy.py) — Write a report document.
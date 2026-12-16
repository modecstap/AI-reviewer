`RunDir` session, numbering, `PropertyFile`, and reading and writing `report.json` and the printed files.

- [atomic_file.py](../../../../ai_reviewer/run_dir/atomic_file.py) — Write a file through a temporary file so readers never see a half write.
- [errors.py](../../../../ai_reviewer/run_dir/errors.py) — Read and write failures of a run dir.
- [files.py](../../../../ai_reviewer/run_dir/files.py) — File-name constants of one run dir.
- [layout.py](../../../../ai_reviewer/run_dir/layout.py) — Create, remove, and name the files of numbered run dirs.
- [printed_report.py](../../../../ai_reviewer/run_dir/printed_report.py) — Printed report: HTML fragment, stylesheet, and PDF.
- [property_file.py](../../../../ai_reviewer/run_dir/property_file.py) — Accept or remove a property findings file after an agent run.
- [reader.py](../../../../ai_reviewer/run_dir/reader.py) — Read the article, property claims, and `report.json` text.
- [session.py](../../../../ai_reviewer/run_dir/session.py) — Handle of one review run `<output_dir>/<N>/`.
- [writer.py](../../../../ai_reviewer/run_dir/writer.py) — Write the printed report into a run dir.

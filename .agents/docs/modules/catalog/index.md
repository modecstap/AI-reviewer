Reads the project `properties/` tree: agent definitions, type numbers, and translations (`ai_reviewer.catalog`).

- [agent_definition_id.py](../../../../ai_reviewer/ai_reviewer/catalog/agent_definition_id.py) — Catalog property id: directory name under `properties/`.
- [catalog.py](../../../../ai_reviewer/ai_reviewer/catalog/catalog.py) — Property catalog facade: agent definitions and names for a language.
- [paths.py](../../../../ai_reviewer/ai_reviewer/catalog/paths.py) — Default `properties/` directory for an installed layout.
- [folders.py](../../../../ai_reviewer/ai_reviewer/catalog/folders.py) — Walk property directories and build agent definitions.
- [text.py](../../../../ai_reviewer/ai_reviewer/catalog/text.py) — Shared UTF-8 read of catalog files.
- [translation.py](../../../../ai_reviewer/ai_reviewer/catalog/translation.py) — Read `translation/<language>.json`.
- [violation_types.py](../../../../ai_reviewer/ai_reviewer/catalog/violation_types.py) — Read violation type numbers from `reference.md`.
- [definition.py](../../../../ai_reviewer/ai_reviewer/catalog/definition.py) — Id and prompt files of the review agent of one property.
- [errors.py](../../../../ai_reviewer/ai_reviewer/catalog/errors.py) — Failures when the property catalog cannot be read.
- [names.py](../../../../ai_reviewer/ai_reviewer/catalog/names.py) — Names of the properties and their claim types in one language.
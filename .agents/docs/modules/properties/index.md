Catalog of `properties/`: agent definitions, type numbers, and translations.

- [agent_definition_id.py](../../../../ai_reviewer/properties/agent_definition_id.py) — Catalog property id: directory name under `properties/`.
- [catalog.py](../../../../ai_reviewer/properties/catalog.py) — Property catalog facade: agent definitions and names for a language.
- [folders.py](../../../../ai_reviewer/properties/folders.py) — Walk property directories and build agent definitions.
- [text.py](../../../../ai_reviewer/properties/text.py) — Shared UTF-8 read of catalog files.
- [translation.py](../../../../ai_reviewer/properties/translation.py) — Read `translation/<language>.json`.
- [violation_types.py](../../../../ai_reviewer/properties/violation_types.py) — Read violation type numbers from `reference.md`.
- [definition.py](../../../../ai_reviewer/properties/definition.py) — Id and prompt files of the review agent of one property.
- [errors.py](../../../../ai_reviewer/properties/errors.py) — Failures when the property catalog cannot be read.
- [names.py](../../../../ai_reviewer/properties/names.py) — Names of the properties and their claim types in one language.

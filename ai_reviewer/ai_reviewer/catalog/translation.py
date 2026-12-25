import json
from pathlib import Path

from ai_reviewer.claims import ClaimTypeID

from .agent_definition_id import AgentDefinitionID
from .errors import PropertyCatalogError
from .text import CatalogText

type Translations = tuple[
    dict[AgentDefinitionID, str],
    dict[AgentDefinitionID, dict[ClaimTypeID, str]],
]


class TranslationFile:
    """Read ``translation/<language>.json`` property and type names."""

    @staticmethod
    def read(path: Path) -> Translations:
        """
        Read a translation file.

        :param path: ``translation/<language>.json``

        :raises PropertyCatalogError: when the file cannot be read or has an
            unexpected shape

        :return: property names and type names by property id
        """
        try:
            root = json.loads(CatalogText.read(path))
        except ValueError as error:
            raise PropertyCatalogError(f"{path}: invalid JSON: {error}") from error
        if not isinstance(root, dict):
            raise PropertyCatalogError(f"{path}: root is not an object")
        properties: dict[AgentDefinitionID, str] = {}
        types: dict[AgentDefinitionID, dict[ClaimTypeID, str]] = {}
        for key, entry in root.items():
            reason = _entry_error(entry)
            if reason:
                raise PropertyCatalogError(f"{path}: {key!r}: {reason}")
            property_id = AgentDefinitionID(key)
            properties[property_id] = entry["name"]
            types[property_id] = {
                ClaimTypeID(number): name
                for number, name in entry["types"].items()
            }
        return properties, types


def _entry_error(entry: object) -> str | None:
    """
    Check the shape of one translation entry.

    :param entry: value of a property id in the translation file

    :return: why the entry is invalid, or None when it is valid
    """
    if not isinstance(entry, dict):
        return "entry is not an object"
    if not isinstance(entry.get("name"), str):
        return "name is not a string"
    types = entry.get("types")
    if not isinstance(types, dict) or not all(
        isinstance(name, str) for name in types.values()
    ):
        return "types is not an object of strings"
    return None
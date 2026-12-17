from pathlib import Path

from .definition import AgentDefinition
from .errors import PropertyCatalogError
from .folders import TRANSLATION_DIR, PropertyFolders
from .names import PropertyNames
from .translation import TranslationFile
from .violation_types import ViolationTypes


class PropertyCatalog:
    """
    Reads the property catalog: one subdirectory per property with its
    ``instruction.md`` and ``reference.md``, the shared ``IO-structure.md``
    and translations ``translation/<language>.json``.
    """

    def __init__(self, root: Path):
        """
        :param root: catalog directory
        """
        self._root = root

    def agents(self) -> tuple[AgentDefinition, ...]:
        """
        Collect the agent definitions of all properties.

        :raises PropertyCatalogError: when the catalog directory cannot be
            listed

        :return: definitions sorted by property id
        """
        return PropertyFolders().agents(self._root)

    def names(self, language: str) -> PropertyNames:
        """
        Collect the property and claim type names in one language.

        A missing translation file means no translations.

        :param language: language code, the translation file name

        :raises PropertyCatalogError: when the catalog, a ``reference.md`` or
            the translation file cannot be read, or the translation file has
            an unexpected shape

        :return: type numbers of every property and the translations
        """
        violation_types = ViolationTypes()
        numbers = {
            agent.id: violation_types.numbers(agent.reference)
            for agent in self.agents()
        }
        path = self._root / TRANSLATION_DIR / f"{language}.json"
        properties, types = (
            TranslationFile.read(path) if path.exists() else ({}, {})
        )
        return PropertyNames(numbers, properties, types)
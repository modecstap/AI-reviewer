from pathlib import Path

from .agent_definition_id import AgentDefinitionID
from .definition import AgentDefinition
from .errors import PropertyCatalogError

IO_STRUCTURE_FILE = "IO-structure.md"
INSTRUCTION_FILE = "instruction.md"
REFERENCE_FILE = "reference.md"
TRANSLATION_DIR = "translation"


class PropertyFolders:
    """Walk property directories and build agent definitions."""

    def agents(self, root: Path) -> tuple[AgentDefinition, ...]:
        """
        Collect the agent definitions of all properties.

        :param root: catalog directory

        :raises PropertyCatalogError: when the catalog directory cannot be
            listed

        :return: definitions sorted by property id
        """
        try:
            directories = [path for path in root.iterdir() if path.is_dir()]
        except OSError as error:
            raise PropertyCatalogError(f"cannot read {root}: {error}") from error
        return tuple(
            AgentDefinition(
                id=AgentDefinitionID(directory.name),
                io_structure=root / IO_STRUCTURE_FILE,
                instruction=directory / INSTRUCTION_FILE,
                reference=directory / REFERENCE_FILE,
            )
            for directory in sorted(directories, key=lambda path: path.name)
            if self._is_property(directory)
        )

    @staticmethod
    def _is_property(directory: Path) -> bool:
        """
        Tell whether a catalog subdirectory is a property.

        :param directory: catalog subdirectory

        :return: True when it holds ``instruction.md`` and ``reference.md``
        """
        if directory.name == TRANSLATION_DIR:
            return False
        return (directory / INSTRUCTION_FILE).is_file() and (
            directory / REFERENCE_FILE
        ).is_file()
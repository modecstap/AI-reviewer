from dataclasses import dataclass


@dataclass(frozen=True)
class AgentDefinitionID:
    """Catalog property id: directory name under ``properties/``."""

    value: str

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return repr(self.value)
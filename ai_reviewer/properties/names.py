from dataclasses import dataclass, field

from ai_reviewer.claims import ClaimTypeID

from .agent_definition_id import AgentDefinitionID


@dataclass(frozen=True)
class PropertyNames:
    """Names of the properties and their claim types in one language."""

    type_numbers: dict[AgentDefinitionID, tuple[ClaimTypeID, ...]] = field(
        default_factory=dict
    )
    property_translations: dict[AgentDefinitionID, str] = field(
        default_factory=dict
    )
    type_translations: dict[AgentDefinitionID, dict[ClaimTypeID, str]] = field(
        default_factory=dict
    )

    def property_ids(self) -> list[AgentDefinitionID]:
        """
        List the properties of the catalog.

        :return: property ids in catalog order
        """
        return list(self.type_numbers)

    def numbers(self, property_id: AgentDefinitionID) -> tuple[ClaimTypeID, ...]:
        """
        List the claim type numbers of a property.

        :param property_id: property id

        :return: type numbers in ``reference.md`` order; empty for an unknown
            property
        """
        return self.type_numbers.get(property_id, ())

    def property_name(self, property_id: AgentDefinitionID) -> str:
        """
        Translate a property name.

        :param property_id: property id

        :return: the translated name, or ``property_id`` without a translation
        """
        return self.property_translations.get(property_id, str(property_id))

    def type_name(
        self, property_id: AgentDefinitionID, number: ClaimTypeID
    ) -> str | None:
        """
        Translate the name of a claim type.

        :param property_id: property id
        :param number: claim type number

        :return: the translated name, or None without a translation
        """
        return self.type_translations.get(property_id, {}).get(number)
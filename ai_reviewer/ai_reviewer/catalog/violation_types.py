import re
from pathlib import Path

from ai_reviewer.claims import ClaimTypeID

from .text import CatalogText

VIOLATION_TYPES_HEADING = "## Violation types"
TYPE_HEADING = re.compile(r"^### (\d+)\. ")


class ViolationTypes:
    """Read ``### N.`` headings under ``## Violation types`` in reference.md."""

    def numbers(self, reference: Path) -> tuple[ClaimTypeID, ...]:
        """
        Collect violation type numbers from a property reference file.

        :param reference: ``reference.md`` of a property

        :raises PropertyCatalogError: when the file cannot be read

        :return: type numbers in file order; empty without the section
        """
        numbers = []
        inside = False
        for line in CatalogText.read(reference).splitlines():
            if line.startswith("## "):
                inside = line.rstrip() == VIOLATION_TYPES_HEADING
            elif inside and (match := TYPE_HEADING.match(line)):
                numbers.append(ClaimTypeID(match.group(1)))
        return tuple(numbers)
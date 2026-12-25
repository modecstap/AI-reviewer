"""In-memory report document, factory and write strategies.

The ``report.json`` format is owned here as internals.
"""

from .entities import ReportChapter, ReportParagraph
from .errors import ReportError, ReportFormatError
from .document import Report
from .factory import ReportFactory
from .writing import Strategy, WriteStrategyFactory

__all__ = [
    "Report",
    "ReportChapter",
    "ReportError",
    "ReportFactory",
    "ReportFormatError",
    "ReportParagraph",
    "Strategy",
    "WriteStrategyFactory",
]

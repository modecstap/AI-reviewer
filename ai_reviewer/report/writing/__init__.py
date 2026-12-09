"""Write strategies for a report document."""

from .json_strategy import JsonStrategy
from .printed_strategy import PrintedStrategy
from .strategy import Strategy

__all__ = [
    "JsonStrategy",
    "PrintedStrategy",
    "Strategy",
]

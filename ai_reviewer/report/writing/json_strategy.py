from pathlib import Path

from ai_reviewer.report.entities import ReportChapter
from ai_reviewer.report.json_format import ReportJson

from .output_file import OutputFile


class JsonStrategy:
    """Writes a report as ``report.json``."""

    def __init__(self, path: Path) -> None:
        """
        Set the destination file.

        :param path: path of ``report.json``
        """
        self._path = path
        self._report_json = ReportJson()
        self._output_file = OutputFile()

    def write(self, chapters: list[ReportChapter]) -> None:
        """
        Encode the chapters and write them atomically.

        :param chapters: chapters of the report

        :raises ReportError: when the file cannot be written
        """
        text = self._report_json.write(chapters)
        self._output_file.write(self._path, text)

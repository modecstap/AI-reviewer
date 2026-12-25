from pathlib import Path

from ai_reviewer.report.entities import ReportChapter
from ai_reviewer.report.errors import ReportError
from ai_reviewer.report.json_format import ReportJson
from ai_reviewer.run_dir import AtomicFile, RunDirWriteError


class JsonStrategy:
    """Writes a report as ``report.json``."""

    def __init__(self, path: Path) -> None:
        """
        Set the destination file.

        :param path: path of ``report.json``
        """
        self._path = path
        self._report_json = ReportJson()
        self._atomic_file = AtomicFile()

    def write(self, chapters: list[ReportChapter]) -> None:
        """
        Encode the chapters and write them atomically.

        :param chapters: chapters of the report

        :raises ReportError: when the file cannot be written
        """
        text = self._report_json.write(chapters)
        try:
            self._atomic_file.write(self._path, text)
        except RunDirWriteError as error:
            raise ReportError(str(error)) from error

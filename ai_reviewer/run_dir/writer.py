from pathlib import Path

from .atomic_file import AtomicFile
from .files import CSS_FILE, HTML_FILE, PDF_FILE
from .printed_report import PrintedReport


class RunDirWriter:
    """Writes the printed report into a run dir."""

    def __init__(self, atomic_file: AtomicFile | None = None) -> None:
        """
        Set up the writer.

        :param atomic_file: atomic file writer; default one when omitted
        """
        self._atomic_file = atomic_file or AtomicFile()

    def write_printed(self, run_dir: Path, printed: PrintedReport) -> None:
        """
        Write the printed report files; replace the previous ones.

        :param run_dir: run dir ``<output_dir>/<N>/``
        :param printed: printed report

        :raises RunDirWriteError: when a file cannot be written
        """
        self._atomic_file.write(run_dir / HTML_FILE, printed.html)
        self._atomic_file.write(run_dir / CSS_FILE, printed.css)
        self._atomic_file.write(run_dir / PDF_FILE, printed.pdf)

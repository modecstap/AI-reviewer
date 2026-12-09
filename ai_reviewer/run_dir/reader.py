import logging
from pathlib import Path

from ai_reviewer.article import ArticleText, MarkedArticle
from ai_reviewer.claims import Claim, ClaimsFormatError, ClaimsParser
from ai_reviewer.properties import AgentDefinitionID

from .errors import RunDirReadError
from .files import ARTICLE_FILE, REPORT_FILE

logger = logging.getLogger(__name__)


class RunDirReader:
    """Reads the article, the property claims and ``report.json`` text."""

    def __init__(
        self,
        article_text: ArticleText | None = None,
        claims_parser: ClaimsParser | None = None,
    ) -> None:
        """
        Set up the reader.

        :param article_text: article text format; default one when omitted
        :param claims_parser: property file parser; default one when omitted
        """
        self._article_text = article_text or ArticleText()
        self._claims_parser = claims_parser or ClaimsParser()

    def read_article(self, run_dir: Path) -> MarkedArticle:
        """
        Read ``article.txt`` of the run dir.

        :param run_dir: run dir ``<output_dir>/<N>/``

        :raises RunDirReadError: when the run dir or ``article.txt`` cannot
            be read

        :return: the article with paragraph texts, chapters in document order
        """
        if not run_dir.is_dir():
            raise RunDirReadError(f"run dir not found: {run_dir}")
        text = self._read(run_dir / ARTICLE_FILE)
        return self._article_text.read(text)

    def read_claims(
        self, run_dir: Path
    ) -> dict[AgentDefinitionID, list[Claim]]:
        """
        Read the claims of every property file; skip broken files.

        A broken file only loses its own claims, not the whole report.

        :param run_dir: run dir ``<output_dir>/<N>/``

        :raises RunDirReadError: when the run dir cannot be listed

        :return: claims by property id, files sorted by path
        """
        claims: dict[AgentDefinitionID, list[Claim]] = {}
        for path in self._property_files(run_dir):
            try:
                text = path.read_text(encoding="utf-8")
                property_id = AgentDefinitionID(path.stem)
                claims[property_id] = self._claims_parser.parse(
                    text, path.stem
                )
            except (OSError, UnicodeDecodeError, ClaimsFormatError) as error:
                logger.warning("skip property file %s: %s", path.name, error)
        return claims

    def read_report_text(self, run_dir: Path) -> str:
        """
        Read ``report.json`` of the run dir as UTF-8 text.

        :param run_dir: run dir ``<output_dir>/<N>/``

        :raises RunDirReadError: when ``report.json`` cannot be read

        :return: the file text
        """
        return self._read(run_dir / REPORT_FILE)

    @staticmethod
    def _property_files(run_dir: Path) -> list[Path]:
        """
        List the property files of the run dir, ``report.json`` excluded.

        :param run_dir: run dir to list

        :raises RunDirReadError: when the run dir cannot be listed

        :return: property files sorted by path
        """
        # Exact suffix match: glob("*.json") is case-insensitive on Windows.
        try:
            return sorted(
                path
                for path in run_dir.iterdir()
                if path.is_file()
                and path.suffix == ".json"
                and path.name != REPORT_FILE
            )
        except OSError as error:
            raise RunDirReadError(f"cannot list {run_dir}: {error}") from error

    @staticmethod
    def _read(path: Path) -> str:
        """
        Read a run dir text file.

        :param path: file to read

        :raises RunDirReadError: when the file cannot be read as UTF-8

        :return: the file text
        """
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise RunDirReadError(f"cannot read {path}: {error}") from error

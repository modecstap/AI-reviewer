import argparse
import sys
from pathlib import Path

from ai_reviewer.ai_pool import PoolStartError
from ai_reviewer.ai_pool.cursor import CursorAgentFactory, MissingApiKeyError
from ai_reviewer.brief import PropertyDocsError
from ai_reviewer.properties import PropertyCatalog, PropertyCatalogError
from ai_reviewer.report import ReportError
from ai_reviewer.review import PROPERTIES_DIR, ReviewRun
from ai_reviewer.run_dir import RunDirReadError, RunDirWriteError
from ai_reviewer.splitter import ArticleReadError

# Re-exported for tests that import PROPERTIES_DIR from this module until 2.2.


class ReviewCommandLine:
    """Command-line entry point: ``python -m ai_reviewer.main``."""

    def run(self, arguments: list[str] | None = None) -> int:
        """
        Review the article named on the command line in a new run dir.

        :param arguments: command-line arguments; ``sys.argv[1:]`` when None

        :return: exit code: 0 on success, 1 on an expected failure
        """
        options = self._argument_parser().parse_args(arguments)
        try:
            run_dir = self._review(
                Path(options.article), Path(options.output_dir)
            )
        except (
            ArticleReadError,
            PropertyCatalogError,
            PoolStartError,
            PropertyDocsError,
            MissingApiKeyError,
            ReportError,
            RunDirReadError,
            RunDirWriteError,
        ) as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        print(run_dir)
        return 0

    def _review(self, article: Path, output_dir: Path) -> Path:
        """
        Run the agents of every catalog property and print their report.

        :param article: path to the article ``.docx``
        :param output_dir: dir of numbered run dirs

        :raises ArticleReadError: when the article cannot be read
        :raises PropertyCatalogError: when the property catalog or its
            translation cannot be read
        :raises PoolStartError: when the agents cannot start
        :raises PropertyDocsError: when every property's docs cannot be read
        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is not set
        :raises ReportError: when the report cannot be built or printed
        :raises RunDirReadError: when a run dir file cannot be read
        :raises RunDirWriteError: when a run dir file cannot be written

        :return: the new run dir
        """
        return ReviewRun().run(article, output_dir)

    @staticmethod
    def _run_agents(
        catalog: PropertyCatalog, text: str, output_dir: Path
    ) -> Path:
        """
        Run the agent of every catalog property on the article.

        :param catalog: property catalog
        :param text: marked-up article text
        :param output_dir: dir of numbered run dirs

        :raises PropertyDocsError: when every property's docs cannot be read
        :raises MissingApiKeyError: when ``CURSOR_API_KEY`` is not set
        :raises PoolStartError: when no agents can run

        :return: the new run dir
        """
        import ai_reviewer.review.run as review_run

        review_run.CursorAgentFactory = CursorAgentFactory
        return ReviewRun().run_agents(catalog, text, output_dir)

    @staticmethod
    def _argument_parser() -> argparse.ArgumentParser:
        """
        Describe the command-line arguments.

        :return: argument parser
        """
        parser = argparse.ArgumentParser(
            prog="python -m ai_reviewer.main",
            description="Review an article .docx against every property "
                        "of ./properties in a new run dir.",
        )
        parser.add_argument("article", help="path to the article .docx")
        parser.add_argument(
            "output_dir", help="dir of numbered run dirs <output_dir>/<N>/"
        )
        return parser


if __name__ == "__main__":
    sys.exit(ReviewCommandLine().run())
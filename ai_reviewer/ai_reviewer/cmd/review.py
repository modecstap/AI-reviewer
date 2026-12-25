"""CLI entry: review one article in a new run dir."""

import argparse
import logging
import sys
from pathlib import Path

from ai_reviewer.errors import ReviewError
from ai_reviewer.review import ReviewRun
from ai_reviewer.review.requirements import ReviewArticle


class ReviewCommandLine:
    """Command-line entry point: ``python -m ai_reviewer.cmd.review``."""

    def run(self, arguments: list[str] | None = None) -> int:
        """
        Review the article named on the command line in a new run dir.

        :param arguments: command-line arguments; ``sys.argv[1:]`` when None

        :return: exit code: 0 on success, 1 on an expected failure
        """
        options = self._argument_parser().parse_args(arguments)
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        article = Path(options.article)
        output_dir = Path(options.output_dir)
        review = ReviewRun()
        try:
            review.broker.publish(ReviewArticle(article, output_dir))
        except ReviewError as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        print(review.outcome.path)
        return 0

    @staticmethod
    def _argument_parser() -> argparse.ArgumentParser:
        """
        Describe the command-line arguments.

        :return: argument parser
        """
        parser = argparse.ArgumentParser(
            prog="python -m ai_reviewer.cmd.review",
            description="Review an article .docx against every property "
            "in the project properties catalog in a new run dir.",
        )
        parser.add_argument("article", help="path to the article .docx")
        parser.add_argument(
            "output_dir", help="dir of numbered run dirs <output_dir>/<N>/"
        )
        return parser


if __name__ == "__main__":
    sys.exit(ReviewCommandLine().run())
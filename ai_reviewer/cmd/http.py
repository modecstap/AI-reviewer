"""Process entry: HTTP review API server."""

import argparse
import os
import sys
from pathlib import Path

import uvicorn

from ai_reviewer.http.app import ReviewApp
from ai_reviewer.http.settings import HttpEnvironment, MissingHttpConfiguration
from ai_reviewer.users import AccountApi


class HttpReviewCommandLine:
    """Command-line entry point: ``python -m ai_reviewer.cmd.http``."""

    def run(self, arguments: list[str] | None = None) -> int:
        """
        Start the HTTP review API on the configured host and port.

        Start the process from the repository root so ``./properties``
        resolves the same way as ``python -m ai_reviewer.cmd.review``.

        :param arguments: command-line arguments; ``sys.argv[1:]`` when None

        :return: exit code after the server stops (normally 0)
        """
        options = self._argument_parser().parse_args(arguments)
        output_root = self._output_root()
        try:
            environment = HttpEnvironment.from_mapping(os.environ)
        except MissingHttpConfiguration as error:
            print(f"error: {error}", file=sys.stderr)
            return 1
        accounts = AccountApi(environment.account_settings())
        application = ReviewApp(output_root, accounts).app
        uvicorn.run(application, host=options.host, port=options.port)
        return 0

    @staticmethod
    def _output_root() -> Path:
        """
        Resolve the HTTP output root directory.

        :return: ``AI_REVIEWER_OUTPUT_DIR`` when set, else ``output``
        """
        from_environment = os.environ.get("AI_REVIEWER_OUTPUT_DIR")
        if from_environment is not None:
            return Path(from_environment)
        return Path("output")

    @staticmethod
    def _argument_parser() -> argparse.ArgumentParser:
        """
        Describe the HTTP server command-line arguments.

        :return: argument parser
        """
        parser = argparse.ArgumentParser(
            prog="python -m ai_reviewer.cmd.http",
            description="Serve the review HTTP API (POST /reviews, WebSocket "
            "events, GET report files). Run from the repo root.",
        )
        parser.add_argument(
            "--host",
            default="127.0.0.1",
            help="listen address (default: 127.0.0.1)",
        )
        parser.add_argument(
            "--port",
            type=int,
            default=8000,
            help="listen port (default: 8000)",
        )
        return parser


if __name__ == "__main__":
    sys.exit(HttpReviewCommandLine().run())
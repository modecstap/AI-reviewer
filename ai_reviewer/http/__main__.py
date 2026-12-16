"""Compatibility entry: ``python -m ai_reviewer.http`` → ``ai_reviewer.cmd.http``."""

import sys

from ai_reviewer.cmd.http import HttpReviewCommandLine

if __name__ == "__main__":
    sys.exit(HttpReviewCommandLine().run())
"""Compatibility entry: ``python -m ai_reviewer.main`` → ``ai_reviewer.cmd.review``."""

import sys

from ai_reviewer.cmd.review import ReviewCommandLine

if __name__ == "__main__":
    sys.exit(ReviewCommandLine().run())
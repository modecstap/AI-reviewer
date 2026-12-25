from ai_reviewer.errors import ReviewError


class RunDirReadError(ReviewError):
    """The run dir, ``article.txt`` or ``report.json`` cannot be read."""


class RunDirWriteError(OSError, ReviewError):
    """A run dir file cannot be written."""

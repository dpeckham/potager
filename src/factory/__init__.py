"""The software factory: turn labelled GitHub issues into reviewed, merged pull requests."""

VERSION = "0.2.0"


class FactoryError(Exception):
    """A failure to report in one line, without a traceback."""

"""Default paths to packaged project directories."""

from pathlib import Path


def default_properties_dir() -> Path:
    """
    Directory of property prompts and references (``properties/``).

    Resolved from the install layout: project root next to the ``ai_reviewer``
    package, not the process working directory.

    :return: absolute path to ``properties/``
    """
    package_root = Path(__file__).resolve().parent.parent
    return package_root.parent / "properties"
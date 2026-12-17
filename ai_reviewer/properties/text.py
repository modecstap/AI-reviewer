from pathlib import Path

from .errors import PropertyCatalogError


class CatalogText:
    """Read catalog files as UTF-8 text."""

    @staticmethod
    def read(path: Path) -> str:
        """
        Read a catalog file.

        :param path: file to read

        :raises PropertyCatalogError: when the file cannot be read as UTF-8

        :return: the file text
        """
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise PropertyCatalogError(f"cannot read {path}: {error}") from error
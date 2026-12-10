from pathlib import Path
from typing import TYPE_CHECKING

from .errors import PdfRenderError

if TYPE_CHECKING:
    from weasyprint import Document

PANGO_HINT = (
    "on Windows install MSYS2, run "
    "'pacman -S mingw-w64-ucrt-x86_64-pango' in the UCRT64 shell and set "
    r"WEASYPRINT_DLL_DIRECTORIES=C:\msys64\ucrt64\bin"
)


class PdfRenderer:
    """Renders the printed report as a PDF with WeasyPrint."""

    def __init__(self, stylesheet: Path) -> None:
        """
        Set up the renderer.

        :param stylesheet: path of the report stylesheet; relative URLs of
            the HTML and CSS resolve against it
        """
        self._base_url = str(stylesheet)

    def render(self, html: str, css: str) -> bytes:
        """
        Render the HTML fragment styled by the stylesheet as a PDF.

        :param html: HTML fragment of the report
        :param css: stylesheet of the report; ``url(fonts/...)`` resolves
            against the stylesheet path

        :raises PdfRenderError: when WeasyPrint or Pango cannot be loaded, or
            the PDF cannot be rendered

        :return: PDF document bytes
        """
        document = self.document(html, css)
        try:
            return document.write_pdf()
        except OSError as error:
            raise PdfRenderError(f"cannot render the PDF: {error}") from error

    def document(self, html: str, css: str) -> "Document":
        """
        Lay out the HTML fragment.

        :param html: HTML fragment of the report
        :param css: stylesheet of the report; ``url(fonts/...)`` resolves
            against the stylesheet path

        :raises PdfRenderError: when WeasyPrint or Pango cannot be loaded, or
            the document cannot be laid out

        :return: the laid-out WeasyPrint document
        """
        try:
            # WeasyPrint loads the native Pango libraries at import time.
            from weasyprint import CSS, HTML
            from weasyprint.text.fonts import FontConfiguration
        except (ImportError, OSError) as error:
            raise PdfRenderError(
                f"cannot load WeasyPrint to render the PDF: {error}; "
                f"{PANGO_HINT}"
            ) from error
        font_config = FontConfiguration()
        try:
            main = CSS(
                string=css, base_url=self._base_url, font_config=font_config
            )
            source = HTML(string=html, base_url=self._base_url)
            return source.render(stylesheets=[main], font_config=font_config)
        except OSError as error:
            raise PdfRenderError(f"cannot render the PDF: {error}") from error

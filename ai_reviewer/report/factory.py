from ai_reviewer.article import MarkedArticle
from ai_reviewer.claims import Claim
from ai_reviewer.properties import AgentDefinitionID

from .builder import ReportBuilder
from .document import Report
from .json_format import ReportJson


class ReportFactory:
    """Builds a ``Report`` from claims or from ``report.json`` text."""

    def __init__(
        self,
        builder: ReportBuilder | None = None,
        report_json: ReportJson | None = None,
    ) -> None:
        """
        Set up the factory.

        :param builder: groups claims by chapter and paragraph
        :param report_json: ``report.json`` format; default one when omitted
        """
        self._builder = builder or ReportBuilder()
        self._report_json = report_json or ReportJson()

    def from_claims(
        self,
        article: MarkedArticle,
        claims: dict[AgentDefinitionID, list[Claim]],
    ) -> Report:
        """
        Build the report from the article and property claims.

        :param article: marked-up article, chapters in document order
        :param claims: claims by property id

        :return: chapters with claims in document order; empty when none
        """
        return Report(self._builder.build(article, claims))

    def from_json(self, text: str, article: MarkedArticle) -> Report:
        """
        Build the report from ``report.json`` text and the article.

        :param text: ``report.json`` content
        :param article: marked-up article with paragraph texts

        :raises ReportFormatError: when the text is invalid JSON, has an
            unexpected shape, or names a paragraph missing from the article

        :return: chapters in ``report.json`` order
        """
        return Report(self._report_json.read(text, article))

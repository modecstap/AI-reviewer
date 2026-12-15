"""``PrepareArticle`` handler: split the docx and create the numbered run dir."""

from ai_reviewer.article import ArticleText
from ai_reviewer.messages import Broker, Requirement
from ai_reviewer.run_dir import RunDirs
from ai_reviewer.splitter import ArticleParser

from ..facts import ArticlePrepared
from ..requirements import PrepareArticle


class PrepareArticleHandler:
    """Parses the article, writes markup, and creates the run dir."""

    def __init__(self, broker: Broker) -> None:
        """
        Set up the handler.

        :param broker: broker used to publish facts
        """
        self._broker = broker

    def handle(self, message: Requirement) -> None:
        """
        Split the docx, number a run dir, write ``article.txt``, publish prepared.

        Parsing and markup run before ``RunDirs.create``, so splitter errors
        leave no run dir.

        :param message: must be ``PrepareArticle``

        :raises TypeError: when ``message`` is not ``PrepareArticle``
        :raises ArticleNotFoundError: when the article path is not a file
        :raises InvalidArticleError: when the file is not a valid .docx
        :raises ArticleReadError: when the .docx cannot be read
        :raises RunDirWriteError: when the run dir or ``article.txt`` cannot be written
        """
        if not isinstance(message, PrepareArticle):
            raise TypeError(f"expected PrepareArticle, got {type(message).__name__}")
        chapters = ArticleParser().parse(message.article)
        text = ArticleText().write(chapters)
        run_dir = RunDirs().create(message.output_dir, text)
        self._broker.publish(ArticlePrepared(run_dir.path))
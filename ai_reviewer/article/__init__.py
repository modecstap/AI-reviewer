"""The article as chapters and paragraphs, and its marked-up text format."""

from .chapter import Chapter
from .chapter_name import ChapterName
from .marked_article import MarkedArticle
from .paragraph_id import ParagraphID
from .text import ArticleText

__all__ = [
    "ArticleText",
    "Chapter",
    "ChapterName",
    "MarkedArticle",
    "ParagraphID",
]

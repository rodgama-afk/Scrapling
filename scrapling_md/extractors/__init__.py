"""Extratores por tipo de fonte."""

from .base import BaseExtractor
from .web import WebExtractor
from .media import MediaExtractor
from .rss import RSSExtractor

__all__ = ["BaseExtractor", "WebExtractor", "MediaExtractor", "RSSExtractor"]

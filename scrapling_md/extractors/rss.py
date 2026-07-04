"""Extrator de feeds RSS / podcasts (parse com lxml, áudio via MediaExtractor)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from ..config import ExtractOptions
from ..models import ExtractionResult, SourceType, slugify
from .base import BaseExtractor


class RSSExtractor(BaseExtractor):
    """Lê um feed RSS/Atom e, opcionalmente, transcreve os episódios de áudio."""

    name = "rss"

    @classmethod
    def can_handle(cls, source: str, options: Optional[ExtractOptions] = None) -> bool:
        path = urlparse(source).path.lower()
        return (
            path.endswith(".rss")
            or path.endswith(".xml")
            or "/feed" in path
            or "/rss" in path
            or "feed" in urlparse(source).query.lower()
        )

    # -- Download + parse -------------------------------------------------
    def _fetch_feed(self, source: str) -> bytes:
        import urllib.request

        req = urllib.request.Request(source, headers={"User-Agent": "scrapling-md/0.1"})
        with urllib.request.urlopen(req, timeout=self.options.timeout) as resp:
            return resp.read()

    @staticmethod
    def _text(node) -> str:
        return (node.text or "").strip() if node is not None else ""

    def _parse(self, raw: bytes) -> Dict[str, Any]:
        from lxml import etree

        root = etree.fromstring(raw)
        ns = {
            "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
            "content": "http://purl.org/rss/1.0/modules/content/",
            "atom": "http://www.w3.org/2005/Atom",
        }

        channel = root.find("channel")
        feed: Dict[str, Any] = {"items": []}
        if channel is not None:  # RSS 2.0
            feed["title"] = self._text(channel.find("title"))
            feed["description"] = self._text(channel.find("description"))
            feed["link"] = self._text(channel.find("link"))
            feed["author"] = self._text(channel.find("itunes:author", ns))
            items = channel.findall("item")
        else:  # Atom
            feed["title"] = self._text(root.find("atom:title", ns))
            feed["description"] = self._text(root.find("atom:subtitle", ns))
            items = root.findall("atom:entry", ns)

        for item in items:
            entry: Dict[str, Any] = {}
            entry["title"] = self._text(item.find("title")) or self._text(item.find("atom:title", ns))
            entry["published"] = (
                self._text(item.find("pubDate"))
                or self._text(item.find("atom:published", ns))
                or self._text(item.find("atom:updated", ns))
            )
            entry["description"] = (
                self._text(item.find("description"))
                or self._text(item.find("itunes:summary", ns))
                or self._text(item.find("atom:summary", ns))
            )
            # Áudio (enclosure RSS ou link Atom).
            audio_url = None
            enclosure = item.find("enclosure")
            if enclosure is not None and "audio" in (enclosure.get("type") or ""):
                audio_url = enclosure.get("url")
            if not audio_url:
                for link in item.findall("atom:link", ns):
                    if "audio" in (link.get("type") or ""):
                        audio_url = link.get("href")
                        break
            entry["audio_url"] = audio_url
            entry["link"] = self._text(item.find("link")) or (
                item.find("atom:link", ns).get("href") if item.find("atom:link", ns) is not None else ""
            )
            entry["duration"] = self._text(item.find("itunes:duration", ns))
            feed["items"].append(entry)
        return feed

    # -- Índice -----------------------------------------------------------
    def _build_index(self, source: str, feed: Dict[str, Any]) -> ExtractionResult:
        lines: List[str] = []
        if feed.get("description"):
            lines.append(feed["description"].strip())
            lines.append("")
        lines.append("## Episódios")
        lines.append("")
        for i, item in enumerate(feed["items"][: self.options.rss_limit], 1):
            title = item.get("title", "Sem título")
            pub = item.get("published", "")
            extra = f" — {pub}" if pub else ""
            lines.append(f"{i}. **{title}**{extra}")
            if item.get("description"):
                snippet = item["description"].strip().split("\n")[0][:200]
                lines.append(f"   - {snippet}")
        metadata = {
            "title": feed.get("title", ""),
            "author": feed.get("author"),
            "feed_url": source,
            "episode_count": len(feed["items"]),
        }
        metadata = {k: v for k, v in metadata.items() if v}
        return ExtractionResult(
            source_url=source,
            source_type=SourceType.RSS,
            title=feed.get("title", "Feed RSS"),
            body_markdown="\n".join(lines).strip(),
            metadata=metadata,
        )

    def extract(self, source: str) -> ExtractionResult:
        raw = self._fetch_feed(source)
        feed = self._parse(raw)
        index = self._build_index(source, feed)

        if not self.options.rss_transcribe:
            return index

        # Transcreve cada episódio (até rss_limit) como filhos do resultado.
        from .media import MediaExtractor

        media = MediaExtractor(self.options)
        for item in feed["items"][: self.options.rss_limit]:
            audio = item.get("audio_url") or item.get("link")
            if not audio:
                continue
            try:
                child = media.extract(audio)
                # Enriquece com metadados do feed quando o áudio não os traz.
                if not child.title:
                    child.title = item.get("title", "")
                child.metadata.setdefault("podcast", feed.get("title", ""))
                child.metadata.setdefault("published", item.get("published", ""))
                index.children.append(child)
            except Exception as exc:
                if self.options.verbose:
                    print(f"[scrapling-md] Falha ao transcrever episódio "
                          f"'{item.get('title')}': {exc}")
                continue
        return index

    @staticmethod
    def episode_slug(title: str, index: int) -> str:
        return f"{index:03d}-{slugify(title)}"

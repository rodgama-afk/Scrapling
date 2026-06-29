"""Extrator de páginas web (HTML → Markdown) usando o Scrapling."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urldefrag, urljoin, urlparse

from ..config import ExtractOptions
from ..models import ExtractionResult, SourceType
from .base import BaseExtractor


class WebExtractor(BaseExtractor):
    """Busca uma página HTML com o Scrapling e converte para Markdown."""

    name = "web"

    @classmethod
    def can_handle(cls, source: str, options: Optional[ExtractOptions] = None) -> bool:
        # É o fallback genérico para qualquer URL http(s). O Router só chega aqui
        # quando os extratores mais específicos (mídia/RSS) não assumem a fonte.
        parsed = urlparse(source)
        return parsed.scheme in ("http", "https")

    # -- Scrapling --------------------------------------------------------
    def _get_fetcher(self):
        """Seleciona o fetcher do Scrapling conforme as opções."""
        choice = (self.options.fetcher or "auto").lower()
        if choice in ("stealth", "stealthy"):
            from scrapling.fetchers import StealthyFetcher

            return StealthyFetcher, True
        if choice in ("dynamic", "browser"):
            from scrapling.fetchers import DynamicFetcher

            return DynamicFetcher, True
        from scrapling.fetchers import Fetcher

        return Fetcher, False

    def _fetch(self, source: str):
        fetcher, is_browser = self._get_fetcher()
        kwargs: Dict[str, Any] = {}
        if is_browser:
            kwargs["network_idle"] = True
        else:
            kwargs["timeout"] = self.options.timeout
        method = getattr(fetcher, "fetch", None) or getattr(fetcher, "get")
        try:
            return method(source, **kwargs)
        except TypeError:
            # Tolera assinaturas que não aceitam algum kwarg específico.
            return method(source)

    # -- Metadados --------------------------------------------------------
    @staticmethod
    def _first(page, selector: str):
        """Retorna o primeiro elemento que casa com o seletor CSS, ou None."""
        try:
            found = page.css(selector)
            return found.first if found else None
        except Exception:
            return None

    def _meta(self, page, name: str, attr: str = "name") -> Optional[str]:
        el = self._first(page, f'meta[{attr}="{name}"]')
        if el is not None:
            content = el.attrib.get("content")
            if content:
                return content.strip()
        return None

    def _extract_metadata(self, page) -> Dict[str, Any]:
        meta: Dict[str, Any] = {}

        # Título: <title> ou og:title.
        title = None
        t = self._first(page, "title")
        if t is not None:
            title = (t.text or "").strip()
        title = title or self._meta(page, "og:title", "property")
        if title:
            meta["title"] = title

        desc = (
            self._meta(page, "description")
            or self._meta(page, "og:description", "property")
        )
        if desc:
            meta["description"] = desc

        author = self._meta(page, "author") or self._meta(page, "article:author", "property")
        if author:
            meta["author"] = author

        site = self._meta(page, "og:site_name", "property")
        if site:
            meta["site_name"] = site

        published = (
            self._meta(page, "article:published_time", "property")
            or self._meta(page, "date")
        )
        if published:
            meta["published"] = published
        return meta

    # Tags de "moldura" da página (menus, rodapés, barras laterais, formulários)
    # que viram lixo no Markdown. NÃO incluímos <header>/<button>: eles costumam
    # conter o título-herói e os CTAs, que são conteúdo legítimo da página.
    _BOILERPLATE_TAGS = ("nav", "footer", "aside", "form")

    def _clean_target(self, target):
        """Devolve um Selector limpo: sem scripts, conteúdo oculto e boilerplate."""
        from scrapling.core.shell import Convertor

        body = self._first(target, "body") or target
        body = Convertor._strip_noise_tags(body)  # script/style/noscript/svg
        body = Convertor._sanitize_for_ai(body)  # ocultos/comentários/invisíveis
        if self.options.strip_boilerplate:
            try:
                root = body._root
                for el in list(root.iter(*self._BOILERPLATE_TAGS)):
                    el.drop_tree()
            except Exception:
                pass
        return body

    def _to_markdown(self, page) -> str:
        """Converte o conteúdo da página em Markdown limpo e contextual."""
        from ..markdown import clean_markdown, html_to_markdown

        target = page
        if self.options.css_selector:
            selected = self._first(page, self.options.css_selector)
            if selected is not None:
                target = selected

        if self.options.main_content_only:
            try:
                clean = self._clean_target(target)
                return html_to_markdown(clean.html_content, image_mode=self.options.image_mode)
            except Exception:
                pass

        html = getattr(target, "html_content", None) or str(target)
        try:
            return html_to_markdown(html, image_mode=self.options.image_mode)
        except Exception:
            from markdownify import markdownify

            return clean_markdown(markdownify(html))

    def fetch_page(self, source: str):
        """Baixa a página e devolve o objeto Selector do Scrapling."""
        return self._fetch(source)

    def build_result(self, page, source: str) -> ExtractionResult:
        """Monta o ``ExtractionResult`` a partir de uma página já baixada."""
        metadata = self._extract_metadata(page)
        body = self._to_markdown(page)
        metadata["word_count"] = len(body.split())
        return ExtractionResult(
            source_url=source,
            source_type=SourceType.WEB,
            title=metadata.get("title", ""),
            body_markdown=body,
            metadata=metadata,
        )

    def extract_links(self, page, base_url: str) -> List[Tuple[str, str]]:
        """Extrai links (url_absoluta, texto) da página, sem duplicatas."""
        links: List[Tuple[str, str]] = []
        seen = set()
        try:
            anchors = page.css("a")
        except Exception:
            return links
        for a in anchors:
            href = a.attrib.get("href")
            if not href:
                continue
            href = href.strip()
            if href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            absolute = urldefrag(urljoin(base_url, href))[0]
            if absolute in seen:
                continue
            seen.add(absolute)
            text = (a.text or "").strip()
            links.append((absolute, text))
        return links

    def extract(self, source: str) -> ExtractionResult:
        page = self._fetch(source)
        return self.build_result(page, source)

"""Crawler recursivo: percorre links internos e extrai cada página para Markdown."""

from __future__ import annotations

import time
from collections import deque
from typing import Callable, List, Optional, Set
from urllib.parse import urlparse

from .config import ExtractOptions
from .extractors.web import WebExtractor
from .models import ExtractionResult, SourceType


def _registrable_domain(host: str) -> str:
    """Retorna o domínio base (ex.: 'www.ci.com.br' -> 'ci.com.br')."""
    host = (host or "").lower()
    if host.startswith("www."):
        host = host[4:]
    parts = host.split(".")
    if len(parts) <= 2:
        return host
    # Heurística simples para domínios .com.br, .co.uk, etc.
    if parts[-2] in {"com", "co", "org", "net", "gov", "edu"} and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


class Crawler:
    """Rastreia um site seguindo links internos em largura (BFS)."""

    def __init__(self, options: Optional[ExtractOptions] = None):
        self.options = options or ExtractOptions()
        self.web = WebExtractor(self.options)

    # -- filtros ----------------------------------------------------------
    def _same_site(self, url: str, root_host: str) -> bool:
        host = urlparse(url).netloc.lower()
        if not host:
            return False
        if self.options.include_subdomains:
            return _registrable_domain(host) == _registrable_domain(root_host)
        rh = root_host[4:] if root_host.startswith("www.") else root_host
        h = host[4:] if host.startswith("www.") else host
        return h == rh

    def _allowed(self, url: str, root_host: str) -> bool:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return False
        if self.options.same_domain_only and not self._same_site(url, root_host):
            return False
        if self.options.url_includes and self.options.url_includes not in url:
            return False
        if self.options.url_excludes and self.options.url_excludes in url:
            return False
        # Ignora extensões de arquivos não-HTML óbvias.
        path = parsed.path.lower()
        if path.endswith((
            ".pdf", ".zip", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp",
            ".mp4", ".mp3", ".css", ".js", ".ico", ".woff", ".woff2", ".xml",
        )):
            return False
        return True

    # -- crawl ------------------------------------------------------------
    def crawl(
        self,
        start_url: str,
        on_page: Optional[Callable[[ExtractionResult, int], None]] = None,
    ) -> List[ExtractionResult]:
        """Percorre o site a partir de ``start_url`` e retorna os resultados.

        ``on_page`` é chamado a cada página extraída com (resultado, profundidade).
        """
        root_host = urlparse(start_url).netloc.lower()
        visited: Set[str] = set()
        results: List[ExtractionResult] = []
        queue: deque = deque([(start_url, 0)])

        while queue and len(results) < self.options.max_pages:
            url, depth = queue.popleft()
            if url in visited:
                continue
            visited.add(url)

            try:
                page = self.web.fetch_page(url)
            except Exception as exc:
                if self.options.verbose:
                    print(f"[crawler] falha ao baixar {url}: {exc}")
                continue

            result = self.web.build_result(page, url)
            result.metadata["depth"] = depth
            results.append(result)
            if on_page:
                on_page(result, depth)
            if self.options.verbose:
                print(f"[crawler] ({len(results)}/{self.options.max_pages}) "
                      f"d{depth} {url}")

            # Enfileira links se ainda houver profundidade.
            if depth < self.options.max_depth:
                for link_url, _text in self.web.extract_links(page, url):
                    if link_url not in visited and self._allowed(link_url, root_host):
                        queue.append((link_url, depth + 1))

            if self.options.crawl_delay:
                time.sleep(self.options.crawl_delay)

        # Remove blocos repetidos em (quase) todas as páginas do site.
        if self.options.dedup_cross_page and len(results) >= 3:
            from .dedup import deduplicate_corpus

            removed = deduplicate_corpus(results)
            if removed and self.options.verbose:
                print(f"[crawler] dedup: {removed} blocos repetidos removidos")

        return results

    def crawl_as_result(self, start_url: str) -> ExtractionResult:
        """Rastreia o site e empacota tudo num único ``ExtractionResult`` índice
        com as páginas como ``children`` (uma por arquivo .md ao salvar)."""
        pages = self.crawl(start_url)
        root = ExtractionResult(
            source_url=start_url,
            source_type=SourceType.WEB,
            title=(pages[0].title if pages else urlparse(start_url).netloc) + " — site",
            body_markdown=self._index_markdown(start_url, pages),
            metadata={
                "site": urlparse(start_url).netloc,
                "pages_crawled": len(pages),
                "max_depth": self.options.max_depth,
            },
            children=pages,
        )
        return root

    @staticmethod
    def _index_markdown(start_url: str, pages: List[ExtractionResult]) -> str:
        lines = [f"Mapa do site rastreado a partir de `{start_url}` "
                 f"({len(pages)} páginas).", "", "## Páginas", ""]
        for i, p in enumerate(pages, 1):
            depth = p.metadata.get("depth", 0)
            indent = "  " * depth
            title = p.title or p.source_url
            lines.append(f"{indent}- [{title}]({p.source_url}) "
                         f"({p.word_count} palavras)")
        return "\n".join(lines)

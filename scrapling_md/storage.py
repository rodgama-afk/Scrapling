"""Organização do dataset: cada scrap vira uma subpasta autocontida.

Layout: ``{out_dir}/{domínio}/{AAAA-MM-DD}/{HH-MM-SS}-{slug}/`` contendo o
``index.md`` (página única ou mapa do site), ``pages/`` (no caso de crawl),
e os opcionais ``MARKETING.md``, ``chunks.jsonl``, além de ``manifest.json`` e
``README.md``.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .config import ExtractOptions
from .models import ExtractionResult, slugify


def _domain(url: str) -> str:
    netloc = urlparse(url).netloc.lower()
    if not netloc:
        return "local"
    netloc = netloc.split("@")[-1].split(":")[0]  # remove credenciais e porta
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc or "local"


def _unique_dir(path: str) -> str:
    if not os.path.exists(path):
        return path
    i = 2
    while os.path.exists(f"{path}-{i}"):
        i += 1
    return f"{path}-{i}"


def scrap_dir(out_dir: str, result: ExtractionResult, when: datetime) -> str:
    """Calcula o caminho da subpasta do scrap (domínio/data/hora-slug)."""
    domain = _domain(result.source_url)
    date = when.strftime("%Y-%m-%d")
    time = when.strftime("%H-%M-%S")
    slug = slugify(result.title or domain)
    base = os.path.join(out_dir, domain, date, f"{time}-{slug}")
    return _unique_dir(base)


def _write(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def _readme(result: ExtractionResult, manifest: Dict[str, Any]) -> str:
    lines = [
        f"# {result.title or 'Scrap'}",
        "",
        f"- **Fonte:** {result.source_url}",
        f"- **Tipo:** {manifest['source_type']}",
        f"- **Capturado em:** {manifest['scraped_at']}",
        f"- **Páginas:** {manifest['page_count']}",
        f"- **Palavras:** {manifest['word_count']}",
        "",
        "## Conteúdo desta pasta",
        "",
    ]
    descr = {
        "index.md": "Conteúdo principal (página única) ou mapa do site (crawl).",
        "MARKETING.md": "Brief de marketing gerado a partir do conteúdo.",
        "chunks.jsonl": "Conteúdo dividido por seções para RAG/embeddings.",
        "manifest.json": "Metadados estruturados deste scrap.",
        "README.md": "Este resumo.",
    }
    page_files = [f for f in manifest["files"] if f.startswith("pages/")]
    for f in manifest["files"]:
        if f.startswith("pages/"):
            continue
        lines.append(f"- `{f}` — {descr.get(f, '')}".rstrip(" —"))
    if page_files:
        lines.append(f"- `pages/` — {len(page_files)} página(s) do site, uma por arquivo.")
    return "\n".join(lines) + "\n"


def save_scrap(
    result: ExtractionResult,
    out_dir: str = "dataset",
    *,
    options: Optional[ExtractOptions] = None,
    marketing: bool = False,
    chunks: bool = False,
    chunk_size: int = 1500,
    emit_manifest: bool = True,
    emit_readme: bool = True,
    when: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Salva um scrap como uma subpasta autocontida. Retorna o manifesto."""
    when = when or datetime.now()
    directory = scrap_dir(out_dir, result, when)
    os.makedirs(directory, exist_ok=True)
    files: List[str] = []

    # Arquivo principal (página única ou índice do site).
    _write(os.path.join(directory, "index.md"), result.to_markdown())
    files.append("index.md")

    # Páginas do crawl, uma por arquivo.
    total_words = result.word_count
    if result.children:
        pages_dir = os.path.join(directory, "pages")
        os.makedirs(pages_dir, exist_ok=True)
        for i, child in enumerate(result.children, 1):
            name = f"{i:03d}-{slugify(child.title or 'pagina')}.md"
            _write(os.path.join(pages_dir, name), child.to_markdown())
            files.append(f"pages/{name}")
            total_words += child.word_count

    # Brief de marketing (a partir das páginas do site ou da própria página).
    if marketing:
        from .marketing import MarketingGenerator

        corpus = result.children if result.children else [result]
        brief = MarketingGenerator().generate(corpus, result.source_url)
        _write(os.path.join(directory, "MARKETING.md"), brief.to_markdown())
        files.append("MARKETING.md")

    # Chunks para RAG (inclui índice + páginas filhas).
    chunk_count = None
    if chunks:
        from .chunking import results_to_chunks, write_jsonl

        ch = results_to_chunks([result], max_chars=chunk_size)
        write_jsonl(ch, os.path.join(directory, "chunks.jsonl"))
        files.append("chunks.jsonl")
        chunk_count = len(ch)

    if emit_readme:
        files.append("README.md")
    if emit_manifest:
        files.append("manifest.json")

    manifest: Dict[str, Any] = {
        "title": result.title,
        "source": result.source_url,
        "source_type": result.source_type.value,
        "scraped_at": when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": "scrapling-md",
        "page_count": 1 + len(result.children),
        "word_count": total_words,
        "chunks": chunk_count,
        "marketing": marketing,
        "files": files,
        "metadata": result.metadata,
    }

    if emit_readme:
        _write(os.path.join(directory, "README.md"), _readme(result, manifest))
    if emit_manifest:
        _write(os.path.join(directory, "manifest.json"),
               json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    manifest["directory"] = directory
    return manifest

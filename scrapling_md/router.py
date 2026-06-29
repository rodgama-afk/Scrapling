"""Roteamento de fontes para o extrator correto e funções de conveniência."""

from __future__ import annotations

import os
from typing import List, Optional
from urllib.parse import urlparse

from .config import ExtractOptions
from .models import ExtractionResult, SourceType
from .extractors import MediaExtractor, RSSExtractor, WebExtractor


class Router:
    """Detecta o tipo de fonte e despacha para o extrator adequado."""

    def __init__(self, options: Optional[ExtractOptions] = None):
        self.options = options or ExtractOptions()

    def detect(self, source: str, force_type: Optional[str] = None) -> SourceType:
        if force_type:
            return SourceType(force_type)
        # Caminho local de arquivo de mídia.
        if os.path.exists(source):
            if MediaExtractor.can_handle(source, self.options):
                return SourceType.MEDIA
        if RSSExtractor.can_handle(source, self.options):
            return SourceType.RSS
        if MediaExtractor.can_handle(source, self.options):
            return SourceType.MEDIA
        if WebExtractor.can_handle(source, self.options):
            return SourceType.WEB
        # Padrão: trata como mídia se for caminho local, senão web.
        if os.path.exists(source):
            return SourceType.MEDIA
        return SourceType.WEB

    def get_extractor(self, source_type: SourceType):
        mapping = {
            SourceType.WEB: WebExtractor,
            SourceType.MEDIA: MediaExtractor,
            SourceType.RSS: RSSExtractor,
        }
        return mapping[source_type](self.options)

    def extract(self, source: str, force_type: Optional[str] = None) -> ExtractionResult:
        source_type = self.detect(source, force_type)
        extractor = self.get_extractor(source_type)
        return extractor.extract(source)


def _unique_path(path: str) -> str:
    """Evita sobrescrever arquivos existentes adicionando um sufixo numérico."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 2
    while os.path.exists(f"{base}-{i}{ext}"):
        i += 1
    return f"{base}-{i}{ext}"


def write_result(result: ExtractionResult, out_dir: str, filename: Optional[str] = None) -> List[str]:
    """Escreve o resultado (e filhos, se houver) em arquivos .md. Retorna os caminhos."""
    os.makedirs(out_dir, exist_ok=True)
    written: List[str] = []

    name = filename or result.suggested_filename()
    if not name.endswith(".md"):
        name += ".md"
    path = _unique_path(os.path.join(out_dir, name))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(result.to_markdown())
    written.append(path)

    # Filhos (ex.: episódios de um podcast) vão para uma subpasta.
    if result.children:
        from .models import slugify

        sub = os.path.join(out_dir, slugify(result.title or "episodios"))
        os.makedirs(sub, exist_ok=True)
        for i, child in enumerate(result.children, 1):
            child_name = f"{i:03d}-{slugify(child.title or 'episodio')}.md"
            child_path = _unique_path(os.path.join(sub, child_name))
            with open(child_path, "w", encoding="utf-8") as fh:
                fh.write(child.to_markdown())
            written.append(child_path)
    return written


# --- API pública de conveniência -----------------------------------------
def extract(
    source: str,
    options: Optional[ExtractOptions] = None,
    force_type: Optional[str] = None,
) -> ExtractionResult:
    """Extrai uma fonte (URL ou caminho) e retorna o ``ExtractionResult``."""
    return Router(options).extract(source, force_type=force_type)


def extract_to_file(
    source: str,
    out_dir: str = ".",
    options: Optional[ExtractOptions] = None,
    force_type: Optional[str] = None,
    filename: Optional[str] = None,
) -> List[str]:
    """Extrai uma fonte e grava o(s) arquivo(s) Markdown. Retorna os caminhos."""
    result = extract(source, options=options, force_type=force_type)
    return write_result(result, out_dir, filename=filename)

"""Deduplicação entre páginas de um mesmo site.

Blocos que se repetem em quase todas as páginas (avisos de cookie, chamadas
globais, rodapés textuais que escaparam) são ruído. Esta etapa detecta linhas
que aparecem em uma fração alta das páginas e as remove do corpo de cada uma.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import List

from .models import ExtractionResult

_HEADING = re.compile(r"^#{1,6}\s")


def _normalize(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip()).lower()


def deduplicate_corpus(
    results: List[ExtractionResult],
    threshold: float = 0.6,
    min_pages: int = 3,
    min_len: int = 15,
) -> int:
    """Remove de cada página as linhas repetidas em >= ``threshold`` das páginas.

    Não toca em headings (estrutura) nem em linhas curtas. Retorna quantas
    linhas distintas foram consideradas boilerplate e removidas.
    """
    pages = [r for r in results if r and r.body_markdown]
    if len(pages) < min_pages:
        return 0

    # Conta em quantas páginas cada linha (normalizada) aparece.
    counts: Counter = Counter()
    for page in pages:
        seen = set()
        for line in page.body_markdown.split("\n"):
            norm = _normalize(line)
            if len(norm) < min_len or _HEADING.match(line.strip()):
                continue
            if norm not in seen:
                seen.add(norm)
                counts[norm] += 1

    cutoff = max(min_pages - 1, int(threshold * len(pages)))
    boilerplate = {norm for norm, c in counts.items() if c >= cutoff}
    if not boilerplate:
        return 0

    for page in pages:
        kept = []
        for line in page.body_markdown.split("\n"):
            norm = _normalize(line)
            if norm in boilerplate and not _HEADING.match(line.strip()):
                continue
            kept.append(line)
        # Recompacta linhas em branco resultantes.
        body = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
        page.body_markdown = body
        page.metadata["word_count"] = len(body.split())

    return len(boilerplate)

"""Divisão do Markdown em chunks por seção (headings) para RAG/embeddings."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List

from .models import ExtractionResult, slugify

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")


def chunk_markdown(result: ExtractionResult, max_chars: int = 1500) -> List[Dict[str, Any]]:
    """Divide o corpo em chunks por seção (cada heading inicia um chunk).

    Seções muito grandes são subdivididas por parágrafos respeitando ``max_chars``.
    Cada chunk carrega metadados da fonte, prontos para indexação.
    """
    body = (result.body_markdown or "").strip()
    base_meta = {
        "source": result.source_url,
        "source_type": result.source_type.value,
        "doc_title": result.title or result.metadata.get("title", ""),
    }

    # Quebra o corpo em seções por heading.
    sections: List[Dict[str, str]] = []
    current = {"heading": result.title or "", "lines": []}
    for line in body.split("\n"):
        m = _HEADING.match(line)
        if m:
            if current["lines"] or current["heading"]:
                sections.append(current)
            current = {"heading": m.group(2).strip(), "lines": []}
        else:
            current["lines"].append(line)
    if current["lines"] or current["heading"]:
        sections.append(current)

    chunks: List[Dict[str, Any]] = []
    base_slug = slugify(result.title or result.source_url)
    for s_idx, section in enumerate(sections):
        text = "\n".join(section["lines"]).strip()
        if not text:
            continue
        for part in _split_by_size(text, max_chars):
            idx = len(chunks)
            chunks.append({
                "id": f"{base_slug}-{idx:03d}",
                **base_meta,
                "section": section["heading"],
                "section_index": s_idx,
                "content": part,
                "char_count": len(part),
            })
    return chunks


def _split_by_size(text: str, max_chars: int) -> List[str]:
    """Subdivide um texto longo por parágrafos sem ultrapassar ``max_chars``."""
    if len(text) <= max_chars:
        return [text]
    parts: List[str] = []
    buff: List[str] = []
    size = 0
    for para in text.split("\n\n"):
        if size + len(para) > max_chars and buff:
            parts.append("\n\n".join(buff).strip())
            buff, size = [], 0
        buff.append(para)
        size += len(para) + 2
    if buff:
        parts.append("\n\n".join(buff).strip())
    return [p for p in parts if p]


def results_to_chunks(results: Iterable[ExtractionResult], max_chars: int = 1500) -> List[Dict[str, Any]]:
    """Gera chunks de uma coleção de resultados (incluindo filhos)."""
    out: List[Dict[str, Any]] = []
    for result in results:
        if not result:
            continue
        out.extend(chunk_markdown(result, max_chars=max_chars))
        for child in result.children:
            out.extend(chunk_markdown(child, max_chars=max_chars))
    return out


def write_jsonl(chunks: List[Dict[str, Any]], path: str) -> str:
    """Escreve os chunks em formato JSON Lines (um objeto por linha)."""
    with open(path, "w", encoding="utf-8") as fh:
        for chunk in chunks:
            fh.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    return path

"""Modelos de dados e utilitários de formatação de Markdown/frontmatter."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class SourceType(str, Enum):
    """Tipo de fonte detectada/extraída."""

    WEB = "web"
    MEDIA = "media"  # vídeo ou áudio (YouTube, Vimeo, arquivos, etc.)
    RSS = "rss"  # feed de podcast / RSS


# Apenas ASCII minúsculo, dígitos e hífen — máxima compatibilidade de nomes.
_SLUG_STRIP = re.compile(r"[^a-z0-9\s-]")
_SLUG_SPACES = re.compile(r"[\s_-]+")


def slugify(value: str, max_length: int = 80) -> str:
    """Transforma um texto em um slug ASCII seguro para nomes de arquivo/pasta.

    Acentos são transliterados (á→a, ç→c, ã→a, ñ→n) e qualquer caractere fora
    de ``[a-z0-9-]`` é descartado, garantindo compatibilidade entre sistemas.
    """
    value = (value or "").strip().lower()
    # Transliteração: decompõe e remove marcas de acentuação (combining marks).
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = _SLUG_STRIP.sub("", value)
    value = _SLUG_SPACES.sub("-", value).strip("-")
    if len(value) > max_length:
        value = value[:max_length].rstrip("-")
    return value or "sem-titulo"


def _yaml_scalar(value: Any) -> str:
    """Serializa um valor escalar para YAML de forma segura (sem dependências)."""
    if value is None:
        return '""'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    # Sempre entre aspas duplas para evitar ambiguidades de YAML.
    escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()
    return f'"{escaped}"'


def to_yaml_frontmatter(data: Dict[str, Any]) -> str:
    """Gera um bloco de frontmatter YAML a partir de um dicionário plano.

    Suporta escalares e listas de escalares. Valores ``None`` ou vazios são
    omitidos para manter o frontmatter limpo.
    """
    lines: List[str] = ["---"]
    for key, value in data.items():
        if value is None or value == "" or value == [] or value == {}:
            continue
        if isinstance(value, (list, tuple, set)):
            items = [v for v in value if v is not None and v != ""]
            if not items:
                continue
            lines.append(f"{key}:")
            for item in items:
                lines.append(f"  - {_yaml_scalar(item)}")
        else:
            lines.append(f"{key}: {_yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines)


@dataclass
class ExtractionResult:
    """Resultado padronizado de uma extração, independente da fonte."""

    source_url: str
    source_type: SourceType
    title: str = ""
    body_markdown: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    # Conteúdo de saída adicional (ex.: episódios de um feed já extraídos).
    children: List["ExtractionResult"] = field(default_factory=list)

    def frontmatter(self) -> Dict[str, Any]:
        """Monta o dicionário de frontmatter combinando campos padrão + metadata."""
        fm: Dict[str, Any] = {
            "title": self.title or self.metadata.get("title", ""),
            "source": self.source_url,
            "source_type": self.source_type.value,
        }
        # Campos comuns conhecidos primeiro, na ordem amigável.
        ordered = (
            "author",
            "uploader",
            "site_name",
            "published",
            "upload_date",
            "duration",
            "duration_string",
            "language",
            "transcript_method",
            "description",
            "tags",
            "word_count",
        )
        for key in ordered:
            if key in self.metadata:
                fm[key] = self.metadata[key]
        # Quaisquer outros metadados não cobertos acima.
        for key, value in self.metadata.items():
            if key not in fm and key != "title":
                fm[key] = value
        fm["extracted_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        fm["generator"] = "scrapling-md"
        return fm

    def to_markdown(self) -> str:
        """Renderiza o documento Markdown completo (frontmatter + corpo)."""
        front = to_yaml_frontmatter(self.frontmatter())
        title_line = f"# {self.title}".strip() if self.title else ""
        parts = [front]
        if title_line:
            parts.append(title_line)
        body = (self.body_markdown or "").strip()
        if body:
            parts.append(body)
        return "\n\n".join(p for p in parts if p) + "\n"

    def suggested_filename(self) -> str:
        """Nome de arquivo sugerido (slug do título), com extensão .md."""
        base = slugify(self.title or self.source_url)
        return f"{base}.md"

    @property
    def word_count(self) -> int:
        return len((self.body_markdown or "").split())

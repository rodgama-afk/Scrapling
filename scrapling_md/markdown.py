"""Conversão HTML→Markdown limpa, com placeholders de imagem e seções em ATX.

Objetivos:
- Refletir fielmente o conteúdo da página (títulos como seções, listas, links).
- Tratar imagens como *placeholders contextuais* (descrição derivada de alt/
  title/figcaption/nome do arquivo) em vez de tags cruas ou base64 gigante.
- Eliminar "lixo": espaços em excesso, linhas em branco repetidas, links vazios,
  comentários HTML e caracteres invisíveis.
"""

from __future__ import annotations

import os
import re
from typing import Optional
from urllib.parse import parse_qsl, unquote, urlencode, urljoin, urlparse, urlunparse

from markdownify import ATX, STRIP, MarkdownConverter

# Parâmetros de rastreamento removidos dos links (item: normalização de links).
_TRACKING_PARAMS = re.compile(
    r"^(utm_[a-z]+|fbclid|gclid|gclsrc|dclid|msclkid|mc_eid|mc_cid|_ga|_gl|"
    r"igshid|mkt_tok|yclid|wickedid|oly_enc_id|oly_anon_id|ref|ref_src|"
    r"ref_url|spm|vero_id|vero_conv|s_cid|cmpid)$",
    re.I,
)


def clean_url(url: str, base_url: Optional[str] = None,
              absolutize: bool = True, strip_tracking: bool = True) -> str:
    """Normaliza um link: resolve relativos para absolutos e remove trackers."""
    if not url:
        return url
    if url.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
        return url
    if absolutize and base_url:
        url = urljoin(base_url, url)
    if strip_tracking:
        try:
            parts = urlparse(url)
            if parts.query:
                kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                        if not _TRACKING_PARAMS.match(k)]
                url = urlunparse(parts._replace(query=urlencode(kept)))
        except Exception:
            pass
    return url

# Imagens de rastreamento / espaçadores que são apenas ruído.
_NOISE_IMG = re.compile(r"(spacer|pixel|1x1|blank|tracking|transparent|clear)\.(gif|png)", re.I)
_IMG_EXT = re.compile(r"\.(png|jpe?g|gif|svg|webp|bmp|ico|avif)$", re.I)


def _humanize_filename(src: str) -> str:
    """Deriva uma descrição legível a partir do nome do arquivo da imagem."""
    if not src:
        return "imagem"
    path = urlparse(src).path
    name = unquote(os.path.basename(path))
    name = _IMG_EXT.sub("", name)
    name = re.sub(r"[-_]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    # Descarta nomes que são só hash/ids sem significado.
    if not name or re.fullmatch(r"[0-9a-f]{6,}", name, re.I) or len(name) < 3:
        return "imagem"
    return name


class ContextMarkdownConverter(MarkdownConverter):
    """MarkdownConverter que transforma imagens em placeholders contextuais."""

    def __init__(self, image_mode: str = "placeholder", base_url: Optional[str] = None,
                 absolute_links: bool = True, strip_tracking: bool = True, **options):
        options.setdefault("heading_style", ATX)  # seções com #, ##, ###
        options.setdefault("strip_document", STRIP)
        options.setdefault("escape_asterisks", False)
        options.setdefault("escape_underscores", False)
        options.setdefault("escape_misc", False)
        super().__init__(**options)
        self.image_mode = image_mode
        self.base_url = base_url
        self.absolute_links = absolute_links
        self.strip_tracking = strip_tracking

    def convert_a(self, el, text, parent_tags):
        """Normaliza o href (absoluto + sem trackers) antes da conversão padrão."""
        if (self.base_url or self.strip_tracking) and el.attrs.get("href"):
            el.attrs["href"] = clean_url(
                el.attrs["href"], self.base_url,
                absolutize=self.absolute_links and bool(self.base_url),
                strip_tracking=self.strip_tracking,
            )
        return super().convert_a(el, text, parent_tags)

    def _image_description(self, el) -> str:
        attrs = getattr(el, "attrs", {}) or {}
        alt = (attrs.get("alt") or "").strip()
        title = (attrs.get("title") or "").strip()
        aria = (attrs.get("aria-label") or "").strip()
        caption = ""
        try:
            fig = el.find_parent("figure")
            if fig is not None:
                fc = fig.find("figcaption")
                if fc is not None:
                    caption = fc.get_text(strip=True)
        except Exception:
            pass
        src = (attrs.get("src") or attrs.get("data-src") or "").strip()
        return alt or title or aria or caption or _humanize_filename(src)

    def convert_img(self, el, text, parent_tags):
        attrs = getattr(el, "attrs", {}) or {}
        src = (attrs.get("src") or attrs.get("data-src") or "").strip()

        # Descarta imagens de rastreamento / espaçadores e pixels 1x1.
        if _NOISE_IMG.search(src):
            return ""
        if str(attrs.get("width")).strip() in ("1", "0") or str(attrs.get("height")).strip() in ("1", "0"):
            return ""

        if self.image_mode == "remove":
            return ""
        if self.image_mode == "keep":
            return super().convert_img(el, text, parent_tags)

        desc = self._image_description(el)

        if self.image_mode == "describe":
            suffix = "" if desc == "imagem" else f" {desc}"
            return f"\n\n> 🖼️ **Imagem:**{suffix}\n\n"

        # "placeholder" (padrão): mantém a imagem, mas com descrição contextual.
        # base64/inline vira um marcador para não poluir o arquivo.
        if src.startswith("data:"):
            out_src = "#imagem-incorporada"
        elif src:
            out_src = clean_url(src, self.base_url,
                                absolutize=self.absolute_links and bool(self.base_url),
                                strip_tracking=self.strip_tracking)
        else:
            out_src = "#"
        label = "Imagem" if desc == "imagem" else f"Imagem: {desc}"
        return f"![{label}]({out_src})"


# --------------------------------------------------------------------------
# Limpeza / normalização do Markdown gerado
# --------------------------------------------------------------------------
_ZWC = re.compile(r"[​‌‍‎‏⁠﻿­]")
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_EMPTY_LINK = re.compile(r"(?<!\!)\[\s*\]\([^)]*\)")  # [](url) sem texto
_EMPTY_TEXT_LINK = re.compile(r"(?<!\!)\[([^\]]+)\]\(\s*\)")  # [texto]() sem url
_MULTISPACE = re.compile(r"[ \t\f\v]{2,}")
_MULTI_BLANK = re.compile(r"\n{3,}")
_TRAILING_WS = re.compile(r"[ \t]+$", re.M)
_BULLET_ONLY = re.compile(r"^\s*[-*+]\s*$")  # marcador de lista vazio
_BULLET_DUP = re.compile(r"^(\s*)([-*+] )(?:[-*+] )+")  # "* * Item" -> "* Item"
_FENCE = re.compile(r"^\s*(```|~~~)")


def clean_markdown(text: str) -> str:
    """Remove espaços, linhas em branco e elementos vazios sem tocar em código."""
    if not text:
        return ""

    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _ZWC.sub("", text)
    text = _HTML_COMMENT.sub("", text)

    out_lines = []
    in_fence = False
    for raw in text.split("\n"):
        if _FENCE.match(raw):
            in_fence = not in_fence
            out_lines.append(raw.rstrip())
            continue
        if in_fence:
            # Preserva o conteúdo de blocos de código intacto.
            out_lines.append(raw)
            continue

        line = raw
        # Remove links vazios e descarta marcadores de lista sem conteúdo.
        line = _EMPTY_LINK.sub("", line)
        line = _EMPTY_TEXT_LINK.sub(r"\1", line)
        if _BULLET_ONLY.match(line):
            continue
        line = _BULLET_DUP.sub(r"\1\2", line)  # colapsa marcadores encadeados
        # Colapsa espaços internos repetidos (preservando indentação inicial).
        indent = len(line) - len(line.lstrip(" "))
        prefix, body = line[:indent], line[indent:]
        body = _MULTISPACE.sub(" ", body)
        line = (prefix + body).rstrip()
        out_lines.append(line)

    text = "\n".join(out_lines)
    text = _TRAILING_WS.sub("", text)
    # Coloca imagens consecutivas em linhas próprias (uma por bloco).
    text = re.sub(r"(\]\([^)]*\))(!\[)", r"\1\n\n\2", text)
    # Garante uma linha em branco antes de cada heading ATX (destaque das seções).
    text = re.sub(r"(?<=\S)\n(#{1,6} )", r"\n\n\1", text)
    # Colapsa 3+ quebras em no máximo uma linha em branco.
    text = _MULTI_BLANK.sub("\n\n", text)
    return text.strip()


def html_to_markdown(html: str, image_mode: str = "placeholder",
                     base_url: Optional[str] = None, absolute_links: bool = True,
                     strip_tracking: bool = True, **options) -> str:
    """Converte HTML em Markdown limpo com placeholders de imagem contextuais."""
    converter = ContextMarkdownConverter(
        image_mode=image_mode, base_url=base_url,
        absolute_links=absolute_links, strip_tracking=strip_tracking, **options,
    )
    md = converter.convert(html or "")
    return clean_markdown(md)

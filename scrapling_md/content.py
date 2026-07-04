"""Extração do conteúdo principal de uma página (readability-lite, sem deps).

Pontua os blocos da página por densidade de texto e penaliza densidade de
links, escolhendo o container que concentra o artigo/conteúdo real — removendo
barras laterais, blocos de "leia também", widgets, etc., que não são `nav`/
`footer` e por isso escapam da remoção de boilerplate.
"""

from __future__ import annotations

from typing import Dict, Optional

# Atalhos semânticos: se existirem e tiverem texto suficiente, são o conteúdo.
_SEMANTIC_XPATHS = (
    ".//main",
    ".//article",
    './/*[@role="main"]',
    './/*[@id="content"]',
    './/*[@id="main"]',
    './/*[@id="main-content"]',
    './/*[contains(@class, "post-content")]',
    './/*[contains(@class, "article-body")]',
    './/*[contains(@class, "entry-content")]',
)

_BLOCK_XPATH = ".//p | .//td | .//pre | .//blockquote | .//li"
_MIN_TEXT = 200  # caracteres mínimos para considerar um bloco como conteúdo


def _text(el) -> str:
    try:
        return " ".join(el.itertext())
    except Exception:
        return el.text or ""


def _text_len(el) -> int:
    return len(_text(el).strip())


def _link_density(el) -> float:
    total = _text_len(el)
    if total == 0:
        return 1.0
    link_len = 0
    for a in el.iterfind(".//a"):
        link_len += len(_text(a).strip())
    return min(1.0, link_len / total)


def extract_main_content(root) -> Optional[object]:
    """Retorna o elemento lxml com o conteúdo principal, ou None.

    ``root`` deve ser um ``HtmlElement`` do lxml (normalmente o ``<body>``).
    """
    if root is None:
        return None

    # 1) Atalho semântico.
    for xpath in _SEMANTIC_XPATHS:
        try:
            for node in root.xpath(xpath):
                if _text_len(node) >= _MIN_TEXT and _link_density(node) < 0.5:
                    return node
        except Exception:
            continue

    # 2) Pontuação por densidade de texto, propagada aos ancestrais.
    scores: Dict[object, float] = {}
    try:
        blocks = root.xpath(_BLOCK_XPATH)
    except Exception:
        return None

    for block in blocks:
        text = _text(block).strip()
        if len(text) < 25:
            continue
        parent = block.getparent()
        if parent is None:
            continue
        score = 1.0 + text.count(",") + text.count(".") + min(len(text) / 100.0, 3.0)
        scores[parent] = scores.get(parent, 0.0) + score
        grandparent = parent.getparent()
        if grandparent is not None:
            scores[grandparent] = scores.get(grandparent, 0.0) + score / 2.0

    if not scores:
        return None

    best = None
    best_score = 0.0
    for el, raw in scores.items():
        adjusted = raw * (1.0 - _link_density(el))
        if adjusted > best_score:
            best_score = adjusted
            best = el

    # Só vale a pena se o melhor candidato tiver conteúdo substancial.
    if best is not None and _text_len(best) >= _MIN_TEXT:
        return best
    return None

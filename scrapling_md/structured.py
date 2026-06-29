"""Extração de dados estruturados (JSON-LD / schema.org) para o frontmatter.

Lê blocos ``<script type="application/ld+json">`` e capta campos úteis como
autor, datas, preço e avaliação, enriquecendo os metadados do documento.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional


def _as_list(value: Any) -> List[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _name_of(value: Any) -> Optional[str]:
    """Extrai um nome legível de um campo que pode ser str, dict ou lista."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, dict):
        return _name_of(value.get("name") or value.get("@id"))
    if isinstance(value, list):
        names = [n for n in (_name_of(v) for v in value) if n]
        return ", ".join(names) if names else None
    return str(value)


def _iter_nodes(data: Any):
    """Percorre recursivamente os nós JSON-LD (lida com @graph e listas)."""
    for item in _as_list(data):
        if not isinstance(item, dict):
            continue
        if "@graph" in item:
            yield from _iter_nodes(item["@graph"])
        else:
            yield item


def _extract_from_node(node: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    types = _as_list(node.get("@type"))
    types = [str(t).lower() for t in types]

    out["schema_type"] = ", ".join(_as_list(node.get("@type"))) or None

    headline = node.get("headline") or node.get("name")
    if headline:
        out["schema_name"] = _name_of(headline)

    author = _name_of(node.get("author") or node.get("creator"))
    if author:
        out["author"] = author

    publisher = _name_of(node.get("publisher"))
    if publisher:
        out["publisher"] = publisher

    if node.get("datePublished"):
        out["published"] = str(node["datePublished"])
    if node.get("dateModified"):
        out["modified"] = str(node["dateModified"])

    desc = node.get("description")
    if isinstance(desc, str) and desc.strip():
        out["schema_description"] = desc.strip()

    # Produto / ofertas.
    if any(t in ("product", "offer", "aggregateoffer") for t in types) or node.get("offers"):
        offers = _as_list(node.get("offers"))
        offer = offers[0] if offers else node
        if isinstance(offer, dict):
            price = offer.get("price") or offer.get("lowPrice")
            if price is not None:
                out["price"] = str(price)
            if offer.get("priceCurrency"):
                out["price_currency"] = str(offer["priceCurrency"])
        brand = _name_of(node.get("brand"))
        if brand:
            out["brand"] = brand

    # Avaliação agregada.
    rating = node.get("aggregateRating")
    if isinstance(rating, dict) and rating.get("ratingValue") is not None:
        out["rating"] = str(rating["ratingValue"])
        if rating.get("reviewCount") is not None:
            out["rating_count"] = str(rating["reviewCount"])

    return {k: v for k, v in out.items() if v not in (None, "", [])}


def extract_jsonld(scripts: List[str]) -> Dict[str, Any]:
    """Recebe o conteúdo de scripts ld+json e devolve um dict de campos úteis.

    O primeiro nó "rico" (Article/Product/etc.) tem prioridade; tipos genéricos
    (WebSite/BreadcrumbList/WebPage) só preenchem o que faltar.
    """
    merged: Dict[str, Any] = {}
    rich_types = ("article", "newsarticle", "blogposting", "product", "recipe",
                  "videoobject", "podcastepisode", "course", "event")
    rich: Dict[str, Any] = {}
    generic: Dict[str, Any] = {}

    for raw in scripts:
        raw = (raw or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue
        for node in _iter_nodes(data):
            fields = _extract_from_node(node)
            if not fields:
                continue
            types = [str(t).lower() for t in _as_list(node.get("@type"))]
            target = rich if any(t in rich_types for t in types) else generic
            for k, v in fields.items():
                target.setdefault(k, v)

    for k, v in rich.items():
        merged.setdefault(k, v)
    for k, v in generic.items():
        merged.setdefault(k, v)
    return merged

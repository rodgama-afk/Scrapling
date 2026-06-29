"""Gera um *brief* de marketing em Markdown a partir do conteúdo rastreado.

Funciona de forma determinística (sem LLM): extrai nome da marca, proposta de
valor, produtos/serviços, CTAs, palavras-chave e gera sugestões de copy (anúncios,
posts e assuntos de e-mail) a partir dos sinais encontrados no site.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Optional
from urllib.parse import urlparse

from .models import ExtractionResult, SourceType

# Stopwords PT/EN compactas para extração de palavras-chave.
_STOPWORDS = set(
    """a o e é de da do das dos em no na nos nas um uma uns umas para por com sem
    que se os as ao aos à às pelo pela como mais menos muito mais ja já não sim
    seu sua seus suas nosso nossa nossos nossas você voce vocês nós nos meu minha
    ou the of and to in for on with at by from this that is are be we you your our
    saiba mais leia clique aqui veja todos toda todas todo entre sobre nossa
    início inicio home menu""".split()
)

# Palavras que indicam páginas de produto/serviço.
_PRODUCT_HINTS = (
    "produto", "produtos", "servico", "serviço", "servicos", "serviços",
    "solucao", "solução", "solucoes", "soluções", "plano", "planos",
    "preco", "preço", "precos", "preços", "product", "service", "solution",
    "pricing", "plans",
)

# Frases comuns de chamada para ação (CTA).
_CTA_PATTERNS = (
    "fale conosco", "entre em contato", "solicite", "peça", "peca", "agende",
    "comece agora", "começe", "comece", "experimente", "teste grátis",
    "teste gratis", "saiba mais", "saber mais", "assine", "cadastre-se",
    "cadastre", "compre", "comprar", "baixe", "baixar", "inscreva-se",
    "demonstração", "demonstracao", "fale com", "quero", "contrate",
)


def _strip_md(text: str) -> str:
    """Remove marcação simples de Markdown deixando texto puro."""
    text = re.sub(r"`{1,3}", "", text)
    text = re.sub(r"[*_#>]+", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)  # links -> texto
    return text.strip()


def _headings(markdown: str) -> List[str]:
    """Extrai títulos (ATX `#` e setext `===`/`---`) de um documento Markdown."""
    out: List[str] = []
    lines = markdown.splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("#"):
            h = line.lstrip("#").strip()
            if h:
                out.append(h)
        elif i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if line and len(nxt) >= 3 and set(nxt) <= {"=", "-"}:
                out.append(line)
    return out


def _sentences(markdown: str) -> List[str]:
    text = _strip_md(markdown)
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) > 30]


class MarketingGenerator:
    """Produz um brief de marketing a partir de uma lista de páginas extraídas."""

    def __init__(self, max_keywords: int = 20):
        self.max_keywords = max_keywords

    # -- sinais -----------------------------------------------------------
    @staticmethod
    def _brand(corpus: List[ExtractionResult], start_url: str) -> str:
        home = corpus[0] if corpus else None
        if home:
            name = home.metadata.get("site_name") or home.title
            if name:
                # Pega só a parte antes de separadores comuns de <title>.
                return re.split(r"\s[|\-–—:]\s", name)[0].strip()
        host = urlparse(start_url).netloc.replace("www.", "")
        return host.split(".")[0].capitalize()

    @staticmethod
    def _tagline(corpus: List[ExtractionResult]) -> str:
        home = corpus[0] if corpus else None
        if not home:
            return ""
        desc = home.metadata.get("description")
        if desc:
            return desc.strip()
        sents = _sentences(home.body_markdown)
        return sents[0] if sents else ""

    def _keywords(self, corpus: List[ExtractionResult]) -> List[str]:
        counter: Counter = Counter()
        for page in corpus:
            text = _strip_md(page.body_markdown).lower()
            for token in re.findall(r"[a-záàâãéêíóôõúüç0-9]{4,}", text):
                if token in _STOPWORDS or token.isdigit():
                    continue
                counter[token] += 1
        return [w for w, _ in counter.most_common(self.max_keywords)]

    def _value_props(self, corpus: List[ExtractionResult]) -> List[str]:
        seen = set()
        props: List[str] = []
        for page in corpus:
            for h in _headings(page.body_markdown):
                clean = _strip_md(h)
                key = clean.lower()
                if 8 <= len(clean) <= 90 and key not in seen and key not in _STOPWORDS:
                    seen.add(key)
                    props.append(clean)
        return props[:12]

    def _products(self, corpus: List[ExtractionResult]) -> List[Dict[str, str]]:
        items: List[Dict[str, str]] = []
        seen = set()
        for page in corpus:
            blob = (page.source_url + " " + (page.title or "")).lower()
            if any(h in blob for h in _PRODUCT_HINTS):
                title = page.title or page.source_url
                if title.lower() in seen:
                    continue
                seen.add(title.lower())
                desc = page.metadata.get("description", "")
                items.append({"title": title, "url": page.source_url, "desc": desc})
        return items[:15]

    def _ctas(self, corpus: List[ExtractionResult]) -> List[str]:
        found = Counter()
        for page in corpus:
            text = _strip_md(page.body_markdown).lower()
            for cta in _CTA_PATTERNS:
                if cta in text:
                    found[cta] += 1
        return [c for c, _ in found.most_common(8)]

    # -- copy gerada ------------------------------------------------------
    def _generated_copy(self, brand: str, tagline: str, props: List[str], keywords: List[str]) -> Dict[str, List[str]]:
        top = props[:3] if props else ([tagline] if tagline else [brand])
        kw = ", ".join(keywords[:5]) if keywords else brand

        ad_headlines = [
            f"{brand}: {p}" if p else brand for p in top
        ]
        social_posts = [
            f"🚀 Conheça a {brand}. {top[0] if top else tagline} "
            f"Saiba mais e transforme seus resultados. #{brand.replace(' ', '')}",
            f"Você sabia? {brand} oferece {top[1] if len(top) > 1 else (tagline or 'soluções sob medida')}. "
            f"Fale com a gente hoje mesmo!",
            f"{tagline or brand} — descubra como a {brand} pode ajudar você. Clique e saiba mais.",
        ]
        email_subjects = [
            f"{brand}: {top[0]}" if top else f"Conheça a {brand}",
            f"Como a {brand} pode ajudar você ({kw})",
        ]
        meta_description = (tagline or (top[0] if top else brand))[:155]
        return {
            "ad_headlines": ad_headlines,
            "social_posts": social_posts,
            "email_subjects": email_subjects,
            "meta_description": [meta_description],
        }

    # -- montagem ---------------------------------------------------------
    def generate(self, corpus: List[ExtractionResult], start_url: str) -> ExtractionResult:
        corpus = [c for c in corpus if c and c.body_markdown]
        brand = self._brand(corpus, start_url)
        tagline = self._tagline(corpus)
        props = self._value_props(corpus)
        products = self._products(corpus)
        ctas = self._ctas(corpus)
        keywords = self._keywords(corpus)
        copy = self._generated_copy(brand, tagline, props, keywords)

        md: List[str] = []
        md.append("## Visão geral da marca")
        md.append(f"- **Marca:** {brand}")
        if tagline:
            md.append(f"- **Proposta/Tagline:** {tagline}")
        md.append(f"- **Site analisado:** {start_url}")
        md.append(f"- **Páginas analisadas:** {len(corpus)}")
        md.append("")

        if props:
            md.append("## Propostas de valor / mensagens-chave")
            md += [f"- {p}" for p in props]
            md.append("")

        if products:
            md.append("## Produtos e serviços identificados")
            for it in products:
                line = f"- **{it['title']}** — {it['url']}"
                if it.get("desc"):
                    line += f"\n  - {it['desc']}"
                md.append(line)
            md.append("")

        if ctas:
            md.append("## Chamadas para ação (CTAs) encontradas")
            md += [f"- {c}" for c in ctas]
            md.append("")

        if keywords:
            md.append("## Palavras-chave / SEO")
            md.append(", ".join(keywords))
            md.append("")

        md.append("## Sugestões de copy gerada")
        md.append("### Títulos de anúncio")
        md += [f"{i}. {h}" for i, h in enumerate(copy["ad_headlines"], 1)]
        md.append("")
        md.append("### Posts para redes sociais")
        md += [f"{i}. {p}" for i, p in enumerate(copy["social_posts"], 1)]
        md.append("")
        md.append("### Assuntos de e-mail")
        md += [f"{i}. {s}" for i, s in enumerate(copy["email_subjects"], 1)]
        md.append("")
        md.append("### Meta description sugerida")
        md.append(copy["meta_description"][0])
        md.append("")

        return ExtractionResult(
            source_url=start_url,
            source_type=SourceType.WEB,
            title=f"Brief de marketing — {brand}",
            body_markdown="\n".join(md).strip(),
            metadata={
                "brand": brand,
                "tagline": tagline,
                "pages_analyzed": len(corpus),
                "keywords": keywords,
                "kind": "marketing-brief",
            },
        )

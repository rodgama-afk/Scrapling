"""Testes do pacote scrapling_md (sem rede e sem Whisper)."""

import os

import pytest

from scrapling_md import ExtractOptions, ExtractionResult, SourceType
from scrapling_md.models import slugify, to_yaml_frontmatter
from scrapling_md.router import Router, write_result
from scrapling_md.extractors.media import MediaExtractor
from scrapling_md.extractors.rss import RSSExtractor
from scrapling_md.extractors.web import WebExtractor


# --- models ---------------------------------------------------------------
def test_slugify():
    assert slugify("Olá, Mundo! Teste 123") == "olá-mundo-teste-123"
    assert slugify("") == "sem-titulo"
    assert slugify("a" * 200).count("a") <= 80


def test_frontmatter_quoting_and_skips_empty():
    fm = to_yaml_frontmatter({"title": 'A "B"', "tags": ["x", "y"], "nada": None, "vazio": ""})
    assert 'title: "A \\"B\\""' in fm
    assert "  - \"x\"" in fm
    assert "nada" not in fm and "vazio" not in fm
    assert fm.startswith("---") and fm.rstrip().endswith("---")


def test_extraction_result_to_markdown_roundtrip():
    r = ExtractionResult(
        source_url="http://x",
        source_type=SourceType.WEB,
        title="Titulo",
        body_markdown="corpo do texto",
        metadata={"author": "Z", "word_count": 3},
    )
    md = r.to_markdown()
    assert md.startswith("---\n")
    assert 'source_type: "web"' in md
    assert "# Titulo" in md
    assert "corpo do texto" in md
    assert r.suggested_filename() == "titulo.md"


# --- detecção de roteamento ----------------------------------------------
@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.youtube.com/watch?v=abc", SourceType.MEDIA),
        ("https://youtu.be/abc", SourceType.MEDIA),
        ("https://vimeo.com/12345", SourceType.MEDIA),
        ("https://site.com/audio.mp3", SourceType.MEDIA),
        ("https://site.com/feed.xml", SourceType.RSS),
        ("https://site.com/podcast/rss", SourceType.RSS),
        ("https://blog.com/artigo-legal", SourceType.WEB),
        ("https://docs.python.org/3/library/os.html", SourceType.WEB),
    ],
)
def test_router_detection(url, expected):
    assert Router().detect(url) == expected


def test_router_force_type():
    assert Router().detect("https://blog.com/x", force_type="rss") == SourceType.RSS


def test_format_duration():
    assert MediaExtractor._format_duration(0) == "00:00"  # capítulo no início
    assert MediaExtractor._format_duration(125) == "02:05"
    assert MediaExtractor._format_duration(3725) == "01:02:05"
    assert MediaExtractor._format_duration(None) == ""


def test_can_handle_media_extensions():
    assert MediaExtractor.can_handle("https://example.com/a.mp4")
    assert MediaExtractor.can_handle("/local/path/song.flac")
    assert not MediaExtractor.can_handle("https://example.com/page.html")


# --- VTT / legendas -------------------------------------------------------
def test_parse_vtt_strips_timestamps_and_dedupes():
    vtt = (
        "WEBVTT\n\n"
        "1\n00:00:00.000 --> 00:00:02.000\nOlá pessoal\n\n"
        "2\n00:00:02.000 --> 00:00:04.000\nOlá pessoal\n\n"
        "3\n00:00:04.000 --> 00:00:06.000\n<c>bem</c> vindos\n"
    )
    text = MediaExtractor._parse_vtt(vtt)
    assert "Olá pessoal" in text
    assert text.count("Olá pessoal") == 1  # dedupe
    assert "bem vindos" in text
    assert "-->" not in text and "WEBVTT" not in text


# --- RSS parsing ----------------------------------------------------------
RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">
<channel>
  <title>Meu Podcast</title>
  <description>Um podcast de teste</description>
  <itunes:author>Host Teste</itunes:author>
  <item>
    <title>Episódio 1</title>
    <pubDate>Mon, 01 Jan 2024 10:00:00 GMT</pubDate>
    <description>Primeiro episódio</description>
    <enclosure url="https://cdn.test/ep1.mp3" type="audio/mpeg" length="1000"/>
  </item>
  <item>
    <title>Episódio 2</title>
    <description>Segundo episódio</description>
    <enclosure url="https://cdn.test/ep2.mp3" type="audio/mpeg" length="2000"/>
  </item>
</channel></rss>""".encode("utf-8")


def test_rss_parse_and_index():
    ext = RSSExtractor(ExtractOptions(rss_transcribe=False))
    feed = ext._parse(RSS_SAMPLE)
    assert feed["title"] == "Meu Podcast"
    assert feed["author"] == "Host Teste"
    assert len(feed["items"]) == 2
    assert feed["items"][0]["audio_url"] == "https://cdn.test/ep1.mp3"

    index = ext._build_index("https://x/feed.xml", feed)
    assert index.source_type == SourceType.RSS
    assert index.metadata["episode_count"] == 2
    assert "Episódio 1" in index.body_markdown


# --- markdown: limpeza e imagens -----------------------------------------
def test_clean_markdown_removes_junk():
    from scrapling_md.markdown import clean_markdown

    dirty = "# Titulo\n\n\n\nTexto    com   espaços.   \n\n\n[]( /vazio )\n[ok](/ok)\n* \n"
    clean = clean_markdown(dirty)
    assert "    " not in clean  # espaços múltiplos colapsados
    assert "\n\n\n" not in clean  # sem 3+ quebras
    assert "[](" not in clean  # link vazio removido
    assert "[ok](/ok)" in clean
    assert not clean.endswith(" ")  # sem espaço/linha final


def test_clean_markdown_preserves_code_blocks():
    from scrapling_md.markdown import clean_markdown

    md = "Texto\n\n```\ndef  f():\n    return  1\n```\n"
    out = clean_markdown(md)
    assert "def  f():" in out  # espaços dentro do código preservados
    assert "    return  1" in out


def test_html_to_markdown_atx_headings():
    from scrapling_md.markdown import html_to_markdown

    md = html_to_markdown("<h1>Titulo</h1><h2>Seção</h2><p>oi</p>")
    assert "# Titulo" in md
    assert "## Seção" in md
    assert "===" not in md and "---" not in md  # nada de setext


def test_image_placeholder_modes():
    from scrapling_md.markdown import html_to_markdown

    html = '<img src="/promo-verao.jpg" alt="Promoção de verão">'
    ph = html_to_markdown(html, image_mode="placeholder")
    assert ph == "![Imagem: Promoção de verão](/promo-verao.jpg)"

    desc = html_to_markdown(html, image_mode="describe")
    assert "🖼️" in desc and "Promoção de verão" in desc and "](" not in desc

    assert html_to_markdown(html, image_mode="remove") == ""


def test_image_base64_and_noise_are_handled():
    from scrapling_md.markdown import html_to_markdown

    # base64 não polui o arquivo
    b64 = html_to_markdown('<figure><img src="data:image/png;base64,AAAA"><figcaption>Gráfico</figcaption></figure>')
    assert "base64" not in b64
    assert "#imagem-incorporada" in b64 and "Gráfico" in b64

    # pixel de rastreamento 1x1 é descartado
    assert html_to_markdown('<img src="/pixel.gif" width="1" height="1">') == ""
    assert html_to_markdown('<img src="/tracking-pixel.gif">') == ""


def test_image_filename_fallback():
    from scrapling_md.markdown import _humanize_filename

    assert _humanize_filename("/img/banner-de-natal.png") == "banner de natal"
    assert _humanize_filename("/img/8a3f9c2e1b.jpg") == "imagem"  # hash -> genérico


# --- web (offline, via Selector) -----------------------------------------
HTML_SAMPLE = (
    '<html><head><title>Meu Artigo</title>'
    '<meta name="description" content="Resumo aqui">'
    '<meta name="author" content="Ana">'
    '<meta property="og:site_name" content="Blog X"></head>'
    '<body><nav>menu</nav><article><h1>Titulo</h1>'
    '<p>Paragrafo <b>importante</b>.</p><script>bad()</script></article></body></html>'
)


def test_web_metadata_and_markdown_offline():
    from scrapling import Selector

    page = Selector(content=HTML_SAMPLE)
    ext = WebExtractor(ExtractOptions(css_selector="article"))
    meta = ext._extract_metadata(page)
    assert meta["title"] == "Meu Artigo"
    assert meta["description"] == "Resumo aqui"
    assert meta["author"] == "Ana"
    assert meta["site_name"] == "Blog X"

    md = ext._to_markdown(page)
    assert "importante" in md
    assert "bad()" not in md  # script removido


# --- escrita de arquivos --------------------------------------------------
# --- crawler (offline) ----------------------------------------------------
def test_registrable_domain():
    from scrapling_md.crawler import _registrable_domain

    assert _registrable_domain("www.ci.com.br") == "ci.com.br"
    assert _registrable_domain("loja.ci.com.br") == "ci.com.br"
    assert _registrable_domain("exemplo.com") == "exemplo.com"
    assert _registrable_domain("www.exemplo.com") == "exemplo.com"


def test_crawler_allowed_filters():
    from scrapling_md.crawler import Crawler

    opts = ExtractOptions(same_domain_only=True, url_excludes="/admin")
    c = Crawler(opts)
    root = "www.ci.com.br"
    assert c._allowed("https://www.ci.com.br/produtos", root)
    assert c._allowed("https://loja.ci.com.br/x", root)  # subdomínio
    assert not c._allowed("https://outrosite.com/x", root)  # outro domínio
    assert not c._allowed("https://www.ci.com.br/admin/login", root)  # excluído
    assert not c._allowed("https://www.ci.com.br/arquivo.pdf", root)  # não-HTML


def test_extract_links_offline():
    from scrapling import Selector
    from scrapling_md.extractors.web import WebExtractor

    html = (
        '<html><body>'
        '<a href="/produtos">Produtos</a>'
        '<a href="https://www.ci.com.br/sobre">Sobre</a>'
        '<a href="#topo">Topo</a>'
        '<a href="mailto:x@y.com">Email</a>'
        '<a href="/produtos">Dup</a>'
        '</body></html>'
    )
    page = Selector(content=html)
    links = WebExtractor().extract_links(page, "https://www.ci.com.br/")
    urls = [u for u, _ in links]
    assert "https://www.ci.com.br/produtos" in urls
    assert "https://www.ci.com.br/sobre" in urls
    assert all("mailto:" not in u and "#" not in u for u in urls)
    assert urls.count("https://www.ci.com.br/produtos") == 1  # sem duplicatas


# --- marketing (offline) --------------------------------------------------
def _fake_corpus():
    home = ExtractionResult(
        "https://acme.com/", SourceType.WEB, title="ACME | Soluções de Pagamento",
        body_markdown="Pague mais rápido\n=================\n\nA ACME facilita pagamentos online.\n\nSegurança total\n---------------\nFale conosco para saber mais.",
        metadata={"site_name": "ACME", "description": "A ACME facilita pagamentos online para empresas."},
    )
    prod = ExtractionResult(
        "https://acme.com/produtos", SourceType.WEB, title="Produtos | ACME",
        body_markdown="# Produtos\n\nMaquininha\n----------\nReceba na hora.\n\nLink de pagamento\n-----------------\nVenda pelo WhatsApp. Solicite uma demonstração.",
        metadata={"description": "Conheça os produtos ACME."},
    )
    return [home, prod]


def test_marketing_generate():
    from scrapling_md.marketing import MarketingGenerator

    brief = MarketingGenerator().generate(_fake_corpus(), "https://acme.com/")
    assert brief.metadata["kind"] == "marketing-brief"
    assert brief.metadata["brand"] == "ACME"
    md = brief.to_markdown()
    assert "Brief de marketing — ACME" in md
    assert "Propostas de valor" in md
    assert "Produtos e serviços identificados" in md
    assert "solicite" in md.lower()  # CTA detectada
    assert "Palavras-chave" in md
    assert "Títulos de anúncio" in md
    # marca aparece nas sugestões de copy
    assert "ACME" in md


def test_marketing_headings_parser():
    from scrapling_md.marketing import _headings

    md = "# Titulo ATX\n\nSetext H1\n=========\n\nSetext H2\n---------\n\nnormal"
    hs = _headings(md)
    assert "Titulo ATX" in hs
    assert "Setext H1" in hs
    assert "Setext H2" in hs
    assert "normal" not in hs


def test_write_result_with_children(tmp_path):
    parent = ExtractionResult(
        source_url="https://x/feed.xml",
        source_type=SourceType.RSS,
        title="Meu Podcast",
        body_markdown="indice",
        metadata={},
        children=[
            ExtractionResult("https://x/ep1.mp3", SourceType.MEDIA, title="Ep 1", body_markdown="t1"),
            ExtractionResult("https://x/ep2.mp3", SourceType.MEDIA, title="Ep 2", body_markdown="t2"),
        ],
    )
    paths = write_result(parent, str(tmp_path))
    assert len(paths) == 3  # índice + 2 episódios
    assert os.path.exists(paths[0])
    assert any("001-ep-1.md" in p for p in paths)
    with open(paths[0], encoding="utf-8") as fh:
        assert "Meu Podcast" in fh.read()

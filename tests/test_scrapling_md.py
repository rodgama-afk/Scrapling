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
    assert slugify("Olá, Mundo! Teste 123") == "ola-mundo-teste-123"  # sem acentos
    assert slugify("Ação & Coração — Ñandú") == "acao-coracao-nandu"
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


# --- normalização de links (item 6) --------------------------------------
def test_clean_url():
    from scrapling_md.markdown import clean_url

    assert clean_url("/x", "https://s.com/a/b") == "https://s.com/x"
    assert clean_url("p?utm_source=n&utm_medium=e&id=42", "https://s.com/") == "https://s.com/p?id=42"
    assert clean_url("p?fbclid=abc&q=1", "https://s.com/") == "https://s.com/p?q=1"
    assert clean_url("#sec", "https://s.com/") == "#sec"
    assert clean_url("mailto:a@b.com") == "mailto:a@b.com"


def test_link_normalization_in_markdown():
    from scrapling_md.markdown import html_to_markdown

    md = html_to_markdown(
        '<a href="/promo?utm_campaign=x&ref=y&pid=9">oferta</a>',
        base_url="https://loja.com/cat/",
    )
    assert md == "[oferta](https://loja.com/promo?pid=9)"


# --- conteúdo principal / readability (item 2) ---------------------------
def test_extract_main_content_drops_sidebar():
    from lxml import html as lhtml

    from scrapling_md.content import extract_main_content

    doc = lhtml.fromstring(
        "<body><aside><h3>Leia também</h3><a href='/a'>A</a><a href='/b'>B</a></aside>"
        "<main><article><p>" + ("Conteúdo principal com muito texto. " * 12) + "</p></article></main>"
        "</body>"
    )
    main = extract_main_content(doc)
    assert main is not None
    text = " ".join(main.itertext())
    assert "Conteúdo principal" in text
    assert "Leia também" not in text


# --- dados estruturados JSON-LD (item 3) ---------------------------------
def test_extract_jsonld_product():
    from scrapling_md.structured import extract_jsonld

    scripts = ['{"@context":"https://schema.org","@type":"Product","name":"Foo",'
               '"brand":{"@type":"Brand","name":"Acme"},'
               '"offers":{"@type":"Offer","price":"99.90","priceCurrency":"BRL"},'
               '"aggregateRating":{"@type":"AggregateRating","ratingValue":"4.5","reviewCount":"10"}}']
    data = extract_jsonld(scripts)
    assert data["price"] == "99.90"
    assert data["price_currency"] == "BRL"
    assert data["brand"] == "Acme"
    assert data["rating"] == "4.5"
    assert data["rating_count"] == "10"


def test_extract_jsonld_graph_and_invalid():
    from scrapling_md.structured import extract_jsonld

    scripts = [
        "isto não é json",
        '{"@graph":[{"@type":"WebSite","name":"Site"},'
        '{"@type":"Article","headline":"Título","author":{"name":"Ana"},"datePublished":"2024-01-02"}]}',
    ]
    data = extract_jsonld(scripts)
    assert data["author"] == "Ana"
    assert data["published"] == "2024-01-02"
    assert data["schema_name"] == "Título"


# --- chunking RAG (item 7) -----------------------------------------------
def test_chunk_markdown_by_section():
    from scrapling_md.chunking import chunk_markdown

    r = ExtractionResult(
        "https://x/p", SourceType.WEB, title="Doc",
        body_markdown="# Doc\n\nIntro.\n\n## Seção A\n\nTexto A.\n\n## Seção B\n\nTexto B.",
        metadata={},
    )
    chunks = chunk_markdown(r)
    sections = [c["section"] for c in chunks]
    assert "Seção A" in sections and "Seção B" in sections
    assert all(c["source"] == "https://x/p" for c in chunks)
    assert all(c["id"].startswith("doc-") for c in chunks)
    a = next(c for c in chunks if c["section"] == "Seção A")
    assert "Texto A." in a["content"]


def test_chunk_splits_large_section():
    from scrapling_md.chunking import chunk_markdown

    big = "\n\n".join(["Parágrafo número %d com bastante conteúdo." % i for i in range(40)])
    r = ExtractionResult("u", SourceType.WEB, title="T", body_markdown="## S\n\n" + big, metadata={})
    chunks = chunk_markdown(r, max_chars=300)
    assert len(chunks) > 1
    assert all(c["char_count"] <= 400 for c in chunks)


def test_write_jsonl(tmp_path):
    import json

    from scrapling_md.chunking import write_jsonl

    p = str(tmp_path / "chunks.jsonl")
    write_jsonl([{"id": "a", "content": "olá"}, {"id": "b", "content": "x"}], p)
    lines = open(p, encoding="utf-8").read().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["content"] == "olá"


# --- deduplicação entre páginas (item 5) ---------------------------------
def test_deduplicate_corpus():
    from scrapling_md.dedup import deduplicate_corpus

    common = "Aceitamos cookies neste site para melhorar a experiência."
    pages = [
        ExtractionResult(f"u{i}", SourceType.WEB, title=f"P{i}",
                         body_markdown=f"# P{i}\n\n{common}\n\nConteúdo único da página {i}.",
                         metadata={})
        for i in range(4)
    ]
    removed = deduplicate_corpus(pages)
    assert removed >= 1
    for i, p in enumerate(pages):
        assert common not in p.body_markdown          # boilerplate removido
        assert f"único da página {i}" in p.body_markdown  # conteúdo único mantido
        assert f"# P{i}" in p.body_markdown            # heading preservado


# --- transcrição em seções (item 4) --------------------------------------
def test_transcript_sections():
    from scrapling_md.transcription import TranscriptionResult, TranscriptSegment

    segs = [
        TranscriptSegment(0, 30, "Parte um."),
        TranscriptSegment(30, 70, "Parte dois."),
        TranscriptSegment(70, 140, "Parte três."),
        TranscriptSegment(140, 160, "Parte quatro."),
    ]
    res = TranscriptionResult(text="...", segments=segs)
    md = res.to_markdown_sections(interval_seconds=120)
    assert "### [00:00]" in md
    assert "### [02:20]" in md  # nova seção após 120s
    assert "Parte um." in md and "Parte quatro." in md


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


# --- organização do dataset (storage) ------------------------------------
def test_scrap_dir_layout():
    from datetime import datetime

    from scrapling_md.storage import _domain, scrap_dir

    assert _domain("https://www.ie.com.br/contato") == "ie.com.br"
    assert _domain("http://127.0.0.1:8099/x") == "127.0.0.1"  # sem porta
    assert _domain("/caminho/local.mp3") == "local"

    r = ExtractionResult("https://www.ie.com.br/sobre", SourceType.WEB, title="Sobre Nós")
    when = datetime(2026, 6, 29, 14, 30, 5)
    d = scrap_dir("dataset", r, when)
    assert d.replace("\\", "/") == "dataset/ie.com.br/2026-06-29/14-30-05-sobre-nos"


def test_save_scrap_single_page(tmp_path):
    from datetime import datetime

    from scrapling_md.storage import save_scrap

    r = ExtractionResult("https://acme.com/p", SourceType.WEB, title="Página X",
                         body_markdown="# Página X\n\nConteúdo.", metadata={"author": "Ana"})
    m = save_scrap(r, str(tmp_path), when=datetime(2026, 1, 2, 3, 4, 5))
    d = m["directory"]
    assert os.path.isfile(os.path.join(d, "index.md"))
    assert os.path.isfile(os.path.join(d, "manifest.json"))
    assert os.path.isfile(os.path.join(d, "README.md"))
    assert "acme.com" in d and "2026-01-02" in d and "03-04-05" in d
    assert m["page_count"] == 1
    assert set(["index.md", "README.md", "manifest.json"]).issubset(set(m["files"]))


def test_save_scrap_crawl_with_extras(tmp_path):
    from datetime import datetime

    from scrapling_md.storage import save_scrap

    root = ExtractionResult(
        "https://acme.com/", SourceType.WEB, title="Acme site",
        body_markdown="## Páginas\n\n- home",
        metadata={},
        children=[
            ExtractionResult("https://acme.com/a", SourceType.WEB, title="A",
                             body_markdown="# A\n\nTexto A.", metadata={}),
            ExtractionResult("https://acme.com/b", SourceType.WEB, title="B",
                             body_markdown="# B\n\nTexto B.", metadata={}),
        ],
    )
    m = save_scrap(root, str(tmp_path), marketing=True, chunks=True,
                   when=datetime(2026, 1, 2, 3, 4, 5))
    d = m["directory"]
    assert os.path.isfile(os.path.join(d, "pages", "001-a.md"))
    assert os.path.isfile(os.path.join(d, "pages", "002-b.md"))
    assert os.path.isfile(os.path.join(d, "MARKETING.md"))
    assert os.path.isfile(os.path.join(d, "chunks.jsonl"))
    assert m["page_count"] == 3
    assert m["marketing"] is True
    assert m["chunks"] and m["chunks"] > 0


def test_save_scrap_never_overwrites(tmp_path):
    from datetime import datetime

    from scrapling_md.storage import save_scrap

    r = ExtractionResult("https://acme.com/p", SourceType.WEB, title="Dup")
    when = datetime(2026, 1, 2, 3, 4, 5)
    d1 = save_scrap(r, str(tmp_path), when=when)["directory"]
    d2 = save_scrap(r, str(tmp_path), when=when)["directory"]  # mesmo instante
    assert d1 != d2  # cria nova pasta em vez de sobrescrever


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

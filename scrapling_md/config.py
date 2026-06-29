"""Opções de configuração compartilhadas pelos extratores."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class ExtractOptions:
    """Configurações que controlam como a extração é feita.

    Atributos:
        fetcher: estratégia de download de páginas web — "auto", "basic",
            "stealth" ou "dynamic". "auto" usa o Fetcher básico do Scrapling.
        main_content_only: se True, tenta isolar o conteúdo principal da página
            (remove menus, scripts, conteúdo oculto) antes de converter.
        css_selector: seletor CSS opcional para extrair apenas parte da página.
        whisper_model: tamanho do modelo faster-whisper (tiny/base/small/medium/
            large-v3). Quanto maior, melhor e mais lento.
        whisper_device: "auto", "cpu" ou "cuda".
        whisper_compute_type: tipo de computação do CTranslate2 (ex.: "int8",
            "float16"). "auto" deixa a biblioteca escolher.
        language: idioma forçado para transcrição (ex.: "pt", "en"). None = auto.
        prefer_subtitles: se True e houver legendas/captions disponíveis no
            vídeo, usa-as em vez de transcrever o áudio com Whisper.
        include_timestamps: inclui marcações de tempo na transcrição.
        rss_limit: número máximo de episódios a processar de um feed RSS.
        rss_transcribe: se True, transcreve o áudio de cada episódio do feed;
            caso contrário gera apenas um índice do feed.
        timeout: timeout (segundos) para downloads de rede.
    """

    # --- Web ---
    fetcher: str = "auto"
    main_content_only: bool = True
    css_selector: Optional[str] = None
    # Remove blocos de navegação/rodapé/menus (nav, header, footer, aside, form).
    strip_boilerplate: bool = True
    # Tratamento de imagens no Markdown:
    #   "placeholder" -> imagem com descrição contextual: ![Imagem: ...](src)
    #   "describe"    -> apenas um aviso de bloco, sem o link: > 🖼️ Imagem: ...
    #   "keep"        -> comportamento padrão do markdownify
    #   "remove"      -> remove as imagens
    image_mode: str = "placeholder"
    # Extrai o bloco de conteúdo principal (readability) descartando sidebars.
    extract_main: bool = True
    # Captura dados estruturados (JSON-LD/schema.org) para o frontmatter.
    structured_data: bool = True
    # Normalização de links no Markdown.
    absolute_links: bool = True       # resolve links relativos -> absolutos
    strip_tracking: bool = True       # remove utm_*, fbclid, gclid, etc.

    # --- Mídia / Whisper ---
    whisper_model: str = "small"
    whisper_device: str = "auto"
    whisper_compute_type: str = "auto"
    language: Optional[str] = None
    prefer_subtitles: bool = False
    include_timestamps: bool = False
    # Agrupa a transcrição em seções com marca de tempo (### [mm:ss]).
    transcript_sections: bool = False
    transcript_section_seconds: int = 120

    # --- RSS / Podcast ---
    rss_limit: int = 10
    rss_transcribe: bool = True

    # --- Crawling recursivo ---
    recursive: bool = False
    max_depth: int = 2
    max_pages: int = 50
    same_domain_only: bool = True
    include_subdomains: bool = True
    url_includes: Optional[str] = None  # só segue URLs contendo esta substring
    url_excludes: Optional[str] = None  # ignora URLs contendo esta substring
    crawl_delay: float = 0.0  # segundos entre requisições (educado)
    dedup_cross_page: bool = True  # remove blocos repetidos em todas as páginas

    # --- Geral ---
    timeout: int = 60
    verbose: bool = False

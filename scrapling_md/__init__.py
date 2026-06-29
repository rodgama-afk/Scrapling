"""Scrapling-MD — extrai conteúdo de páginas, vídeos e áudios da web e salva
em Markdown (com frontmatter YAML) pronto para aprendizado/treino de IA.

Construído sobre o `Scrapling` (páginas web → markdown), `yt-dlp` (vídeo/áudio
de centenas de plataformas) e `faster-whisper` (transcrição local de áudio).

Uso como biblioteca:

    from scrapling_md import extract, extract_to_file

    result = extract("https://exemplo.com/artigo")
    print(result.to_markdown())

    path = extract_to_file("https://youtu.be/...", out_dir="dataset/")
"""

from .models import ExtractionResult, SourceType
from .router import Router, extract, extract_to_file
from .config import ExtractOptions
from .crawler import Crawler
from .marketing import MarketingGenerator

__version__ = "0.1.0"

__all__ = [
    "extract",
    "extract_to_file",
    "Router",
    "Crawler",
    "MarketingGenerator",
    "ExtractionResult",
    "SourceType",
    "ExtractOptions",
    "__version__",
]

"""Interface de linha de comando do scrapling-md."""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from .config import ExtractOptions
from .router import Router, write_result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scrapling-md",
        description=(
            "Extrai conteúdo de páginas web, vídeos, áudios e podcasts e salva "
            "em Markdown (com frontmatter YAML) para aprendizado/treino de IA."
        ),
    )
    parser.add_argument(
        "sources",
        nargs="*",
        help="Uma ou mais URLs / caminhos de arquivo. Use também --batch.",
    )
    parser.add_argument(
        "-o", "--out-dir", default="output",
        help="Pasta de saída dos arquivos .md (padrão: ./output).",
    )
    parser.add_argument(
        "--batch",
        help="Arquivo de texto com uma fonte (URL/caminho) por linha.",
    )
    parser.add_argument(
        "-t", "--type", choices=["web", "media", "rss"], default=None,
        help="Força o tipo de fonte em vez de autodetectar.",
    )
    parser.add_argument(
        "--stdout", action="store_true",
        help="Imprime o Markdown no terminal em vez de gravar arquivos.",
    )

    web = parser.add_argument_group("web")
    web.add_argument(
        "--fetcher", choices=["auto", "basic", "stealth", "dynamic"], default="auto",
        help="Estratégia de download de páginas (padrão: auto).",
    )
    web.add_argument(
        "--full-page", action="store_true",
        help="Não isola o conteúdo principal; converte a página inteira.",
    )
    web.add_argument(
        "--css", default=None, help="Seletor CSS para extrair só parte da página.",
    )
    web.add_argument(
        "--image-mode", choices=["placeholder", "describe", "keep", "remove"],
        default="placeholder",
        help="Como tratar imagens: placeholder contextual (padrão), describe "
             "(aviso sem link), keep (markdown normal) ou remove.",
    )
    web.add_argument(
        "--keep-boilerplate", action="store_true",
        help="Mantém nav/cabeçalho/rodapé/menus (por padrão são removidos).",
    )
    web.add_argument(
        "--no-main-content", action="store_true",
        help="Desliga a extração do conteúdo principal (readability).",
    )
    web.add_argument(
        "--no-structured", action="store_true",
        help="Não captura dados estruturados (JSON-LD/schema.org).",
    )
    web.add_argument(
        "--keep-tracking", action="store_true",
        help="Mantém parâmetros de rastreamento (utm_*, fbclid, ...) nos links.",
    )
    web.add_argument(
        "--relative-links", action="store_true",
        help="Não converte links relativos em absolutos.",
    )

    media = parser.add_argument_group("mídia / whisper")
    media.add_argument(
        "--whisper-model", default="small",
        help="Modelo faster-whisper (tiny/base/small/medium/large-v3).",
    )
    media.add_argument("--device", default="auto", help="auto/cpu/cuda.")
    media.add_argument(
        "--language", "-l", default=None,
        help="Idioma forçado para transcrição (ex.: pt, en). Padrão: auto.",
    )
    media.add_argument(
        "--prefer-subtitles", action="store_true",
        help="Usa legendas existentes quando houver, em vez de transcrever.",
    )
    media.add_argument(
        "--timestamps", action="store_true",
        help="Inclui marcações de tempo na transcrição.",
    )
    media.add_argument(
        "--transcript-sections", action="store_true",
        help="Agrupa a transcrição em seções com marca de tempo (### [mm:ss]).",
    )
    media.add_argument(
        "--section-seconds", type=int, default=120,
        help="Duração de cada seção da transcrição em segundos (padrão: 120).",
    )

    crawl = parser.add_argument_group("crawler recursivo")
    crawl.add_argument(
        "-r", "--recursive", action="store_true",
        help="Rastreia o site seguindo links internos a partir da URL inicial.",
    )
    crawl.add_argument("--max-depth", type=int, default=2, help="Profundidade máxima (padrão: 2).")
    crawl.add_argument("--max-pages", type=int, default=50, help="Máximo de páginas (padrão: 50).")
    crawl.add_argument(
        "--all-domains", action="store_true",
        help="Permite seguir links para fora do domínio inicial.",
    )
    crawl.add_argument("--url-includes", default=None, help="Só segue URLs que contenham esta substring.")
    crawl.add_argument("--url-excludes", default=None, help="Ignora URLs que contenham esta substring.")
    crawl.add_argument("--delay", type=float, default=0.0, help="Segundos entre requisições (educado).")
    crawl.add_argument(
        "--no-dedup", action="store_true",
        help="Não remove blocos repetidos entre páginas do site.",
    )
    crawl.add_argument(
        "--marketing", action="store_true",
        help="Gera um brief de marketing (MARKETING.md) a partir do conteúdo rastreado/extraído.",
    )

    rss = parser.add_argument_group("rss / podcast")
    rss.add_argument(
        "--rss-limit", type=int, default=10,
        help="Máximo de episódios a processar de um feed (padrão: 10).",
    )
    rss.add_argument(
        "--no-transcribe", action="store_true",
        help="Para RSS, gera apenas o índice do feed, sem transcrever áudios.",
    )

    out = parser.add_argument_group("saída para RAG")
    out.add_argument(
        "--chunks", action="store_true",
        help="Gera também um chunks.jsonl (conteúdo dividido por seções).",
    )
    out.add_argument(
        "--chunk-size", type=int, default=1500,
        help="Tamanho máximo (caracteres) de cada chunk (padrão: 1500).",
    )

    parser.add_argument("-v", "--verbose", action="store_true", help="Saída detalhada.")
    return parser


def _options_from_args(args: argparse.Namespace) -> ExtractOptions:
    fetcher = args.fetcher
    if fetcher == "basic":
        fetcher = "auto"
    return ExtractOptions(
        fetcher=fetcher,
        main_content_only=not args.full_page,
        css_selector=args.css,
        image_mode=args.image_mode,
        strip_boilerplate=not args.keep_boilerplate,
        extract_main=not args.no_main_content,
        structured_data=not args.no_structured,
        absolute_links=not args.relative_links,
        strip_tracking=not args.keep_tracking,
        transcript_sections=args.transcript_sections,
        transcript_section_seconds=args.section_seconds,
        dedup_cross_page=not args.no_dedup,
        whisper_model=args.whisper_model,
        whisper_device=args.device,
        language=args.language,
        prefer_subtitles=args.prefer_subtitles,
        include_timestamps=args.timestamps,
        rss_limit=args.rss_limit,
        rss_transcribe=not args.no_transcribe,
        recursive=args.recursive,
        max_depth=args.max_depth,
        max_pages=args.max_pages,
        same_domain_only=not args.all_domains,
        url_includes=args.url_includes,
        url_excludes=args.url_excludes,
        crawl_delay=args.delay,
        verbose=args.verbose,
    )


def _collect_sources(args: argparse.Namespace) -> List[str]:
    sources: List[str] = list(args.sources)
    if args.batch:
        with open(args.batch, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    sources.append(line)
    return sources


def main(argv: Optional[List[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    sources = _collect_sources(args)
    if not sources:
        parser.error("informe ao menos uma fonte (URL/caminho) ou use --batch.")

    options = _options_from_args(args)
    router = Router(options)

    exit_code = 0
    # Corpus acumulado (para gerar o brief de marketing ao final).
    corpus: List = []

    for source in sources:
        try:
            if options.recursive and (args.type in (None, "web")):
                from .crawler import Crawler

                print(f"[scrapling-md] Rastreando (recursivo): {source}", file=sys.stderr)
                crawler = Crawler(options)
                result = crawler.crawl_as_result(source)
                corpus.extend(result.children)
            else:
                print(f"[scrapling-md] Extraindo: {source}", file=sys.stderr)
                result = router.extract(source, force_type=args.type)
                corpus.append(result)
                corpus.extend(result.children)
        except Exception as exc:
            print(f"[scrapling-md] ERRO em {source}: {exc}", file=sys.stderr)
            exit_code = 1
            continue

        if args.stdout:
            print(result.to_markdown())
            for child in result.children:
                print("\n\n" + "=" * 60 + "\n\n")
                print(child.to_markdown())
        else:
            paths = write_result(result, args.out_dir)
            for path in paths:
                print(f"[scrapling-md] Gravado: {path}", file=sys.stderr)

    # Geração de chunks (.jsonl) para RAG a partir de todo o conteúdo.
    if args.chunks and corpus and not args.stdout:
        import os

        from .chunking import results_to_chunks, write_jsonl

        chunks = results_to_chunks(corpus, max_chars=args.chunk_size)
        os.makedirs(args.out_dir, exist_ok=True)
        path = write_jsonl(chunks, os.path.join(args.out_dir, "chunks.jsonl"))
        print(f"[scrapling-md] Chunks RAG ({len(chunks)}): {path}", file=sys.stderr)

    # Geração de marketing a partir de todo o conteúdo coletado.
    if args.marketing and corpus:
        from .marketing import MarketingGenerator

        brief = MarketingGenerator().generate(corpus, sources[0])
        if args.stdout:
            print("\n\n" + "=" * 60 + "\n\n")
            print(brief.to_markdown())
        else:
            paths = write_result(brief, args.out_dir, filename="MARKETING.md")
            for path in paths:
                print(f"[scrapling-md] Brief de marketing: {path}", file=sys.stderr)

    return exit_code


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

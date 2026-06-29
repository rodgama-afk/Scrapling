# Scrapling-MD

**Extraia conteúdo de qualquer página web, vídeo, áudio ou podcast e salve em
Markdown (com frontmatter YAML) pronto para aprendizado/treino de IA.**

Construído sobre o [Scrapling](https://github.com/D4Vinci/Scrapling) (páginas
web → Markdown), [yt-dlp](https://github.com/yt-dlp/yt-dlp) (vídeo/áudio de
centenas de plataformas) e [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
(transcrição local de áudio).

## Por que Markdown + frontmatter?

Cada documento gerado começa com metadados estruturados e em seguida o conteúdo
limpo, o que é ideal para RAG, embeddings e fine-tuning:

```markdown
---
title: "Como funciona o protocolo HTTP"
source: "https://exemplo.com/http"
source_type: "web"
author: "Maria Silva"
published: "2024-03-10"
word_count: 1234
extracted_at: "2026-06-29T11:00:00Z"
generator: "scrapling-md"
---

# Como funciona o protocolo HTTP

(conteúdo convertido para Markdown...)
```

## Instalação

```bash
# tudo (web + vídeo/áudio + transcrição local)
pip install "scrapling[extractor]"
scrapling install            # baixa os navegadores do Scrapling (para JS/stealth)

# ou granular
pip install "scrapling[fetchers]"   # páginas web
pip install "scrapling[media]"      # vídeo/áudio (yt-dlp)
pip install "scrapling[whisper]"    # transcrição local (faster-whisper)
```

A transcrição de áudio também exige o **ffmpeg** instalado no sistema.

## Uso pela linha de comando

```bash
# Página web → Markdown
scrapling-md "https://exemplo.com/artigo" -o dataset/

# Vídeo do YouTube (baixa o áudio e transcreve localmente)
scrapling-md "https://youtu.be/VIDEO_ID" -o dataset/ --whisper-model small -l pt

# Usar legendas existentes quando houver (mais rápido, sem transcrever)
scrapling-md "https://youtu.be/VIDEO_ID" --prefer-subtitles

# Podcast / feed RSS — transcreve os episódios mais recentes
scrapling-md "https://feeds.exemplo.com/podcast.xml" --rss-limit 5 -o dataset/

# Vários itens de um arquivo (uma URL por linha)
scrapling-md --batch urls.txt -o dataset/

# Imprimir no terminal em vez de salvar
scrapling-md "https://exemplo.com" --stdout
```

### Principais opções

| Opção | Descrição |
|-------|-----------|
| `-o, --out-dir` | Pasta de saída dos arquivos `.md` (padrão `./output`). |
| `-t, --type {web,media,rss}` | Força o tipo de fonte em vez de autodetectar. |
| `--fetcher {auto,basic,stealth,dynamic}` | Estratégia de download de páginas. |
| `--css SELETOR` | Extrai apenas parte da página (ex.: `article`). |
| `--full-page` | Converte a página inteira (sem isolar o conteúdo principal). |
| `--whisper-model` | Modelo Whisper: `tiny`/`base`/`small`/`medium`/`large-v3`. |
| `--language, -l` | Idioma da transcrição (ex.: `pt`, `en`). Padrão: auto. |
| `--prefer-subtitles` | Usa legendas existentes em vez de transcrever. |
| `--timestamps` | Inclui marcações de tempo na transcrição. |
| `--rss-limit` | Máximo de episódios processados de um feed. |
| `--no-transcribe` | Para RSS, gera só o índice do feed. |
| `--stdout` | Imprime o Markdown em vez de gravar arquivos. |

## Uso como biblioteca

```python
from scrapling_md import extract, extract_to_file, ExtractOptions

# Extrair e obter o resultado em memória
result = extract("https://exemplo.com/artigo")
print(result.title)
print(result.metadata)
print(result.to_markdown())

# Extrair e salvar direto em arquivos .md
paths = extract_to_file("https://youtu.be/VIDEO_ID", out_dir="dataset/")
print("Arquivos gerados:", paths)

# Configurar opções
opts = ExtractOptions(
    whisper_model="medium",
    language="pt",
    prefer_subtitles=True,
    css_selector="article",
)
result = extract("https://exemplo.com", options=opts)
```

## Como funciona o roteamento automático

1. **RSS/Podcast** — URLs de feed (`.xml`, `.rss`, `/feed`, `/rss`).
2. **Mídia** — domínios de vídeo/áudio (YouTube, Vimeo, SoundCloud, etc.) ou
   arquivos de mídia (`.mp4`, `.mp3`, `.wav`, ...). Baixa o áudio e transcreve.
3. **Web** — qualquer outra URL `http(s)`: busca a página com o Scrapling,
   remove ruído (scripts, conteúdo oculto) e converte para Markdown.

Use `-t/--type` para forçar um tipo quando a detecção automática não bastar.

## Arquitetura

```
scrapling_md/
├── __init__.py        # API pública: extract(), extract_to_file()
├── config.py          # ExtractOptions (configurações)
├── models.py          # ExtractionResult, frontmatter YAML, slug
├── transcription.py    # Wrapper do faster-whisper (import lazy)
├── router.py          # Detecção de tipo + escrita de arquivos
├── cli.py             # Interface de linha de comando
└── extractors/
    ├── web.py         # HTML → Markdown (Scrapling + markdownify)
    ├── media.py       # vídeo/áudio (yt-dlp) → transcrição
    └── rss.py         # feeds RSS/podcast (lxml) → episódios
```

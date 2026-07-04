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

### Crawling recursivo + geração de marketing

```bash
# Rastreia o site inteiro (seguindo links internos) e salva uma página por .md
scrapling-md "https://www.exemplo.com.br/" --recursive --max-depth 2 --max-pages 50 -o dataset/

# Rastreia e gera um brief de marketing (MARKETING.md) a partir de todo o conteúdo
scrapling-md "https://www.exemplo.com.br/" --recursive --marketing -o dataset/

# Restringir o que é seguido
scrapling-md "https://www.exemplo.com.br/" -r --url-includes "/blog" --url-excludes "/admin" --delay 0.5
```

O modo recursivo segue apenas links do **mesmo domínio** (incluindo subdomínios)
por padrão, respeita `--max-depth`/`--max-pages` e ignora arquivos não-HTML
(PDF, imagens, etc.). Use `--all-domains` para liberar links externos e
`--delay` para um crawl mais educado.

O `MARKETING.md` gerado contém: visão geral da marca, propostas de valor,
produtos/serviços identificados, CTAs encontradas, palavras-chave/SEO e
sugestões de copy (títulos de anúncio, posts e assuntos de e-mail) — tudo
derivado de forma determinística do conteúdo rastreado.

### Organização do dataset

Cada scrap é salvo como uma **subpasta autocontida**, organizada por
domínio e data, sem misturar execuções diferentes:

```
dataset/
└── ie.com.br/
    └── 2026-06-29/
        └── 14-30-05-pagina-inicial/
            ├── index.md        # página única OU mapa do site (crawl)
            ├── pages/           # (crawl) uma página do site por arquivo
            │   ├── 001-....md
            │   └── ...
            ├── MARKETING.md     # se --marketing
            ├── chunks.jsonl     # se --chunks
            ├── manifest.json    # metadados (fonte, data, arquivos, contagens)
            └── README.md        # resumo humano do scrap
```

- A hora (`HH-MM-SS`) no caminho garante que **cada execução cria uma pasta
  nova** — re-scrapes nunca sobrescrevem o histórico.
- `MARKETING.md` e `chunks.jsonl` ficam **dentro** da pasta do scrap (são
  gerados a partir do conteúdo daquele scrap).
- A porta e credenciais são removidas do nome do domínio (compatível com
  Windows). Caminhos locais usam o domínio `local`.

### Qualidade do Markdown gerado

O Markdown é pós-processado para refletir fielmente a página, sem lixo:

- **Seções destacadas:** títulos em estilo ATX (`#`, `##`, `###`), com linha em
  branco antes de cada seção.
- **Sem espaços/linhas em excesso:** espaços múltiplos colapsados, no máximo uma
  linha em branco entre blocos, sem espaços no fim das linhas. Blocos de código
  (```` ``` ````) são preservados intactos.
- **Imagens como placeholders contextuais** (`--image-mode`): a descrição é
  derivada de `alt` → `title` → `aria-label` → `figcaption` → nome do arquivo.
  - `placeholder` (padrão): `![Imagem: Promoção de verão](/promo.jpg)`
  - `describe`: `> 🖼️ **Imagem:** Promoção de verão` (sem link)
  - `keep`: markdown de imagem padrão · `remove`: remove as imagens
  - Imagens em **base64** viram `#imagem-incorporada` (não poluem o arquivo) e
    **pixels de rastreamento/espaçadores** (1x1, `tracking-pixel.gif`, etc.) são
    descartados.
- **Remoção de "moldura":** `nav`, `footer`, `aside` e `form` são removidos por
  padrão (use `--keep-boilerplate` para manter). O `header` e os botões são
  preservados, pois costumam conter o título-herói e os CTAs.
- **Limpeza de lixo:** links vazios (`[](url)`), marcadores de lista vazios,
  comentários HTML e caracteres invisíveis (zero-width) são removidos.
- **Conteúdo principal (readability):** detecta e isola o bloco do artigo,
  descartando barras laterais e blocos de "leia também" que não são
  `nav`/`footer` (`--no-main-content` para desligar).
- **Dados estruturados:** captura JSON-LD/schema.org (autor, datas, preço,
  marca, avaliação) direto no frontmatter (`--no-structured` para desligar).
- **Tabelas:** `<table>` é preservada como tabela Markdown.
- **Links normalizados:** relativos viram absolutos e parâmetros de
  rastreamento (`utm_*`, `fbclid`, `gclid`, ...) são removidos.
- **Deduplicação entre páginas (crawl):** blocos repetidos em quase todas as
  páginas (banner de cookies, chamadas globais) são removidos.
- **Transcrição em seções:** `--transcript-sections` agrupa o áudio em seções
  com marca de tempo (`### [mm:ss]`), ótimo para navegação e chunking.
- **Chunks para RAG:** `--chunks` gera um `chunks.jsonl` com o conteúdo dividido
  por seção (headings) e metadados, pronto para embeddings.

### Principais opções

| Opção | Descrição |
|-------|-----------|
| `-o, --out-dir` | Pasta de saída dos arquivos `.md` (padrão `./output`). |
| `-t, --type {web,media,rss}` | Força o tipo de fonte em vez de autodetectar. |
| `--fetcher {auto,basic,stealth,dynamic}` | Estratégia de download de páginas. |
| `--css SELETOR` | Extrai apenas parte da página (ex.: `article`). |
| `--full-page` | Converte a página inteira (sem isolar o conteúdo principal). |
| `--image-mode` | `placeholder` (padrão) / `describe` / `keep` / `remove`. |
| `--keep-boilerplate` | Mantém nav/rodapé/menus (por padrão são removidos). |
| `--no-main-content` | Desliga a extração do conteúdo principal (readability). |
| `--no-structured` | Não captura dados estruturados (JSON-LD/schema.org). |
| `--keep-tracking` | Mantém parâmetros `utm_*`/`fbclid`/... nos links. |
| `--relative-links` | Não converte links relativos em absolutos. |
| `--transcript-sections` | Agrupa a transcrição em seções com marca de tempo. |
| `--section-seconds` | Duração de cada seção da transcrição (padrão: 120s). |
| `--no-dedup` | Não remove blocos repetidos entre páginas do site. |
| `--chunks` | Gera também `chunks.jsonl` (conteúdo dividido por seção). |
| `--chunk-size` | Tamanho máximo de cada chunk em caracteres (padrão: 1500). |
| `--whisper-model` | Modelo Whisper: `tiny`/`base`/`small`/`medium`/`large-v3`. |
| `--language, -l` | Idioma da transcrição (ex.: `pt`, `en`). Padrão: auto. |
| `--prefer-subtitles` | Usa legendas existentes em vez de transcrever. |
| `--timestamps` | Inclui marcações de tempo na transcrição. |
| `--rss-limit` | Máximo de episódios processados de um feed. |
| `--no-transcribe` | Para RSS, gera só o índice do feed. |
| `-r, --recursive` | Rastreia o site seguindo links internos. |
| `--max-depth` / `--max-pages` | Limites do crawler (padrão: 2 / 50). |
| `--all-domains` | Permite seguir links para fora do domínio inicial. |
| `--url-includes` / `--url-excludes` | Filtra URLs por substring. |
| `--delay` | Segundos entre requisições (crawl educado). |
| `--marketing` | Gera um brief de marketing (`MARKETING.md`). |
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

# Crawling recursivo + salvar como scrap organizado (subpasta própria)
from scrapling_md import Crawler, save_scrap, ExtractOptions

opts = ExtractOptions(recursive=True, max_depth=2, max_pages=50)
site = Crawler(opts).crawl_as_result("https://www.exemplo.com.br/")
manifest = save_scrap(site, "dataset", marketing=True, chunks=True)
print("Scrap salvo em:", manifest["directory"])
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
├── markdown.py        # Conversor HTML→MD limpo + imagens + links normalizados
├── content.py         # Extração do conteúdo principal (readability-lite)
├── structured.py      # Dados estruturados JSON-LD/schema.org → frontmatter
├── dedup.py           # Deduplicação de blocos entre páginas
├── chunking.py        # Divisão por seções → chunks.jsonl (RAG)
├── crawler.py         # Crawler recursivo (BFS, mesmo domínio)
├── marketing.py       # Gerador de brief de marketing
├── router.py          # Detecção de tipo + escrita de arquivos
├── cli.py             # Interface de linha de comando
└── extractors/
    ├── web.py         # HTML → Markdown (Scrapling + markdownify)
    ├── media.py       # vídeo/áudio (yt-dlp) → transcrição
    └── rss.py         # feeds RSS/podcast (lxml) → episódios
```

## Melhorias já implementadas

- ✅ **Extração de conteúdo principal (readability)** — `content.py`
- ✅ **Tabelas Markdown + dados estruturados (JSON-LD/schema.org)** — `structured.py`
- ✅ **Transcrição em seções com timestamps** — `transcription.py`
- ✅ **Deduplicação entre páginas** — `dedup.py`
- ✅ **Normalização de links (absolutos + sem trackers)** — `markdown.py`
- ✅ **Chunking para RAG (`chunks.jsonl`)** — `chunking.py`

## Roadmap (dependem de LLM)

1. **Descrição real de imagens via visão (LLM):** modo `--image-mode ai` que
   envia a imagem a um modelo de visão e escreve uma legenda factual.
2. **Resumo automático no frontmatter:** campo `summary` gerado por LLM.
3. **Diarização de locutores** na transcrição (modelo dedicado, ex.: pyannote).

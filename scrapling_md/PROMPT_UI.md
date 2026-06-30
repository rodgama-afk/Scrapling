# PROMPT — Protótipo de UI do `scrapling_md` (artifact React de arquivo único, bilíngue PT/EN)

## 1. PAPEL E CONTEXTO

Você é um(a) **engenheiro(a) de front-end sênior + designer(a) de produto** especialista em React, design systems e UX de ferramentas para desenvolvedores. Sua tarefa é gerar **um único arquivo React** (componente raiz `export default function App()`), renderizável diretamente como **artifact no Claude**, que sirva de **protótipo de alta fidelidade** para a interface gráfica do produto `scrapling_md`.

**O que é o `scrapling_md`:** uma ferramenta (CLI + biblioteca Python, construída sobre o Scrapling) que:
- Extrai conteúdo de **páginas web, vídeos, áudios e podcasts** e salva em **Markdown com frontmatter YAML**, pronto para treino/RAG de IA.
- Faz **crawling recursivo** de sites (BFS, mesmo domínio, profundidade/limite de páginas, dedup de boilerplate entre páginas).
- Gera **brief de marketing** (`MARKETING.md`) e **chunks JSONL** (`chunks.jsonl`) para RAG.
- Organiza cada captura ("scrap") em subpastas no padrão `{out_dir}/{domínio}/{AAAA-MM-DD}/{HH-MM-SS}-{slug}/`.

Você está construindo o **painel de controle visual (dashboard SaaS) que envolve essa engine**. **NÃO há backend:** tudo é simulado no cliente com **dados fictícios realistas** embutidos no próprio arquivo. A interface deve permitir que o usuário: (1) configure e dispare um scrap com **todas** as opções reais da engine; (2) acompanhe a **fila/histórico de jobs**; (3) inspecione o **resultado renderizado**; (4) navegue pelo **dataset** gerado.

Raciocine como diretor(a) de produto: priorize clareza, fluxo de tarefa e **fidelidade 1:1 com as opções e saídas reais** da engine — nenhuma opção inventada, nenhuma opção real omitida. Entregue **somente o código do artifact**, completo, polido e sem placeholders vazios: tudo preenchido com dados fictícios realistas e navegável de ponta a ponta.

## 2. RESTRIÇÕES TÉCNICAS DO ARTIFACT (OBRIGATÓRIAS)

1. **Arquivo único** React exportando um componente default (`export default function App()`). Subcomponentes e hooks auxiliares no mesmo arquivo. Sem múltiplos arquivos, sem imports de CSS externo.
2. **Stack permitida:** React (hooks), **Tailwind CSS** (apenas classes utilitárias do core; sem arquivo de config), **`lucide-react`** para ícones (ex.: `Plus`, `Globe`, `Film`, `Rss`, `Play`, `Pause`, `CheckCircle2`, `XCircle`, `Loader2`, `FileText`, `FolderTree`, `Search`, `Sun`, `Moon`, `Languages`, `Download`, `Copy`, `ChevronRight`, `ChevronDown`, `Clock`, `AlertTriangle`, `Inbox`, `Sparkles`, `Braces`, `Image`, `Link2`, `Settings2`, `ListTree`, `Tags`, `Captions` — use apenas ícones que existam de fato em `lucide-react`), e **`recharts`** somente se necessário (ex.: mini-gráfico de KPIs, palavras por página ou char_count por chunk; mantenha leve). Nenhuma outra dependência.
3. **ZERO chamadas de rede e sem recursos remotos.** Proibido `fetch`, `axios`, `XMLHttpRequest`, `WebSocket`, CDNs em runtime, URLs externas de imagem. Toda imagem deve ser placeholder via CSS/SVG inline ou bloco com ícone. Todo dado vem de constantes JS no topo do arquivo (`MOCK_JOBS`, `MOCK_DATASET`, `MOCK_MANIFEST`, `MOCK_CHUNKS`, `MOCK_MARKETING`, `MOCK_MARKDOWN`, `MOCK_MARKDOWN_MEDIA`, `MOCK_README`, `MOCK_SITEMAP`, `I18N`).
4. **Estado via React hooks** (`useState`/`useReducer`/`useMemo`/`useEffect`/`useRef`). Sem libs de estado ou router externos; navegação entre telas via estado local. `localStorage` é opcional e, se usado, deve estar protegido por `try/catch` com fallback em memória — nunca deixe quebrar no artifact. Não acesse `window`/`document` durante o render.
5. **Modo claro e escuro** controlado por estado (classe `dark` aplicada no container raiz + variantes `dark:` do Tailwind). NÃO depender de `prefers-color-scheme`; o toggle é manual, o padrão inicial é claro, e o estado persiste durante a sessão. Sem flashes.
6. **Responsivo:** funciona de 360px (mobile) a 1440px+ (desktop). Sidebar colapsa em menu/abas no mobile; formulários reflowam para coluna única; tabelas viram cartões empilhados.
7. **Acessível (WCAG AA):** contraste mínimo 4.5:1 em ambos os temas; todo controle de formulário com `<label>` associado; foco visível (`focus-visible:ring`); navegação por teclado; `aria-label`/`aria-pressed`/`role` em ícones-botão, toggles e abas; `aria-live="polite"` para progresso e mudanças de status; alvos de toque ≥ 40px.
8. **Robustez de runtime:** monta sem erros, sem dependências indefinidas, sem warnings óbvios (keys em listas, deps de `useEffect`, cleanup de timers).
9. **Simulação de progresso** permitida com `setInterval`/`setTimeout` **apenas para animar a barra de um job "rodando"** (nunca para rede); limpe os timers no cleanup do `useEffect`.

## 3. DESIGN SYSTEM

### 3.1 Estética e paleta
Dashboard SaaS moderno, limpo e espaçoso: tipografia legível, hierarquia clara, cantos arredondados, sombras sutis, bom uso de espaço em branco, microinterações suaves. Paleta **neutra (slate/zinc) + uma única cor de destaque** (use **índigo**, coerentemente em CTAs, estados ativos e acentos).

| Token | Claro | Escuro |
|---|---|---|
| `bg-app` (fundo da página) | `bg-slate-50` | `bg-slate-950` |
| `bg-surface` (cards/painéis) | `bg-white` | `bg-slate-900` |
| `bg-surface-2` (sub-painéis, hover) | `bg-slate-100` | `bg-slate-800` |
| `border` | `border-slate-200` | `border-slate-800` |
| `text-primary` | `text-slate-900` | `text-slate-100` |
| `text-secondary` | `text-slate-500` | `text-slate-400` |
| **accent** | `indigo-600` | `indigo-500` |
| accent-hover | `indigo-700` | `indigo-400` |
| accent-soft (badge/realce) | `indigo-50 / text-indigo-700` | `indigo-950/40 / text-indigo-300` |

**Cores semânticas de status** (consistentes em badges, ícones e barras):
- **Rodando / running:** âmbar `amber-500` (ícone `Loader2` girando).
- **Concluído / done:** verde `emerald-500` (`CheckCircle2`).
- **Erro / error:** vermelho `rose-500` (`XCircle`).
- **Na fila / queued:** slate `slate-400` (`Clock`).

### 3.2 Tipografia
- Família: stack do sistema (`font-sans`). Monoespaçada (`font-mono`) para URLs, caminhos de pasta, JSON, YAML, comandos de CLI e chunks.
- Escala: título de página `text-2xl font-semibold`; título de card `text-base font-semibold`; rótulo de campo `text-sm font-medium`; corpo `text-sm`; auxiliar/hint `text-xs text-secondary`.

### 3.3 Espaçamento, raio, sombra
- Grid base 4px. Padding interno de cards `p-5`/`p-6`; gap entre cards `gap-4`/`gap-6`.
- Raio: cards `rounded-2xl`; inputs/botões `rounded-lg`; badges/pills `rounded-full`.
- Sombra: `shadow-sm` em repouso, `shadow-md` em hover de cartões interativos. No escuro, preferir bordas a sombras.
- Microinterações: `transition`/`duration-200` em hover/active/focus; `animate-pulse` em skeletons; spinner/pulse em jobs "rodando"; barras de progresso animadas; toasts de confirmação ao copiar.

### 3.4 Biblioteca de componentes (defina como subcomponentes reutilizáveis no arquivo)
- `<Button variant="primary|secondary|ghost|danger" size="sm|md">` com estados disabled e loading.
- `<TextField label hint error>`, `<TextArea>`, `<NumberField>` (com min/max/step), `<SelectField options>`, `<ComboField>` (Select com lista de sugestões **mas que também aceita valor livre digitado** — usado para campos `str` de domínio aberto), `<Toggle>` (switch on/off com rótulo e descrição), `<RadioGroup>` (para escolhas tipo `image-mode`).
- `<StatusBadge tone="running|done|error|queued|neutral|accent">`.
- `<Card title icon actions>`, `<SectionHeader>`, `<FormSection>` (card colapsável), `<Tabs>`, `<Tooltip>` (mostra o flag CLI equivalente e o default).
- `<EmptyState icon title description action>`, `<ErrorState>`, `<Skeleton>`, `<ProgressBar value indeterminate>`.
- `<KeyValue>` (linha rótulo:valor), `<CodeBlock language>` (mono, com botão copiar), `<Tree>`/`<TreeNode>` (árvore do dataset), `<MarkdownPreview>` (mini-renderer próprio), `<Toast>`.
- `<CliPreview>`: barra fixa no rodapé do formulário que **monta em tempo real o comando `scrapling-md` equivalente** às opções selecionadas.

### 3.5 Layout global
- **Sidebar esquerda** (colapsável; vira abas no mobile) com logo "scrapling_md", botão primário "Novo scrap" no topo, e os 4 itens de navegação com ícone: **Novo scrap**, **Jobs**, **Resultado**, **Dataset**. Item ativo destacado com a cor de acento.
- **Topbar:** título da tela atual à esquerda; à direita o **toggle de tema** (Sol/Lua) e o **toggle de idioma** (PT | EN, segmented control com `Languages`).
- Conteúdo em container `max-w-[1200px]` centralizado, com respiro generoso.
- **Estado central:** um `useReducer` (ou conjunto organizado de `useState`) mantendo `theme`, `lang`, `activeScreen`, `jobs[]`, `selectedJobId`, `selectedDatasetPath` e o `formState` completo do "Novo scrap". As telas leem desse estado e despacham ações; a navegação não recarrega dados.

## 4. INTERNACIONALIZAÇÃO (PT/EN)

- **Todas** as strings visíveis vêm de um dicionário `I18N = { pt: {...}, en: {...} }`. Nenhuma string hard-coded na JSX. Forneça um helper `t('chave')` que lê de `I18N[lang]`. Idioma padrão: PT-BR.
- O toggle de idioma no topbar troca o idioma globalmente e instantaneamente (estado `lang`).
- **Traduzir:** rótulos, hints, nomes de telas, estados (loading/empty/error), tooltips, botões, mensagens de status, descrições de cada arquivo de saída e nomes de seções do formulário.
- **NÃO traduzir** (identificadores da engine): nomes de flags CLI (`--fetcher`, `--max-depth`…), chaves de JSON/YAML do manifest e dos chunks, caminhos de pasta, e valores de enum técnicos (`web`/`media`/`rss`, `placeholder`/`describe`/`keep`/`remove`, `auto`/`stealth`/`dynamic`, etc.). Conteúdo fictício (markdown de exemplo, títulos de jobs) pode permanecer no idioma original; a **chrome da interface** é que deve ser 100% traduzida.

Exemplos de pares (inclua estes e todos os demais necessários):
- `newScrap`: PT "Novo scrap" / EN "New scrap"
- `jobs`: PT "Fila & Histórico" / EN "Queue & History"
- `running`: PT "Rodando" / EN "Running"
- `done`: PT "Concluído" / EN "Done"
- `error`: PT "Erro" / EN "Error"
- `queued`: PT "Na fila" / EN "Queued"
- `mainContentOnly`: PT "Só conteúdo principal" / EN "Main content only"
- `emptyJobs`: PT "Nenhum job ainda. Crie seu primeiro scrap." / EN "No jobs yet. Create your first scrap."
- `inMemoryNotWritten`: PT "(em memória, não gravado)" / EN "(in memory, not written)"
- `freeValueAllowed`: PT "aceita valor livre" / EN "free value allowed"

## 5. MODELO DE DADOS FICTÍCIO (fiel à engine real)

Defina constantes no topo. A estrutura abaixo **espelha exatamente** os artefatos reais. Respeite nomes de campos, **ordem**, tipos e formatos.

### 5.0 Reconciliação dos dois defaults da pasta de saída (REGRA OBRIGATÓRIA — leia antes de qualquer mock)
A engine tem **dois defaults distintos** para a pasta de saída, e a UI **deve representar essa distinção sem contradição**:
- **Default da flag CLI `-o/--out-dir` = `output`.** É este o valor que aparece no campo do formulário (Tela 1), no `<CliPreview>` (`… -o output`) e em qualquer comando reconstruído (Tela 2).
- **Default do parâmetro programático `out_dir` da biblioteca/`save_scrap()` = `dataset`.** É o valor usado quando se chama a API Python sem passar `out_dir`.

Convenção única para resolver a aparente contradição:
1. **Toda a UI que reflete o uso via CLI usa `output`** como raiz das pastas — isto inclui a **árvore do Dataset (Tela 4)**, o caminho final de exemplo mostrado no campo `-o/--out-dir`, os `files`/caminhos exibidos e os mocks. Ou seja: a raiz padrão visível em todo o protótipo é `output/`.
2. No **tooltip do campo `-o/--out-dir`** e numa **nota informativa** no topo da Tela 4, explicite textualmente (string i18n) a diferença: *"Default da flag CLI: `output`. Default do parâmetro programático `out_dir` da biblioteca: `dataset`. Este protótipo usa `output` por refletir o uso via CLI."* Assim os dois defaults aparecem **documentados**, mas **só `output` é usado como raiz** — eliminando a inconsistência.

### 5.1 Layout de pastas (real)
`{out_dir}/{domínio}/{AAAA-MM-DD}/{HH-MM-SS}-{slug}/` contendo **sempre** `index.md`; opcionalmente `pages/` (só em crawl/feed com filhos), `MARKETING.md`, `chunks.jsonl`; e por padrão `README.md` e `manifest.json`. Conforme a §5.0, a **raiz `{out_dir}` exibida em todo o protótipo é `output`** (default da flag CLI). `domínio`: minúsculo, sem `www.`, sem porta, sem credenciais; vazio → `local`. `slug`: ASCII `[a-z0-9-]`, máx. 80 chars, vazio → `sem-titulo`; colisão → sufixo `-2`, `-3`. Reflita isto exatamente na árvore do Dataset e na lista `files`.

### 5.2 `MOCK_MANIFEST` — schema **exato** do `manifest.json`
Campos **nesta ordem**. A chave `directory` aparece só na resposta em memória de `save_scrap()`, **NÃO** existe dentro do arquivo gravado — represente isso visualmente como "(em memória, não gravado)" e não a inclua no JSON exibido:
```json
{
  "title": "Plataforma de Analytics em Tempo Real — Acme Data",
  "source": "https://acme.data/produto/analytics",
  "source_type": "web",
  "scraped_at": "2026-06-29T18:42:07Z",
  "generator": "scrapling-md",
  "page_count": 12,
  "word_count": 8421,
  "chunks": 37,
  "marketing": true,
  "files": ["index.md","pages/001-visao-geral.md","pages/002-precos.md","MARKETING.md","chunks.jsonl","README.md","manifest.json"],
  "metadata": { "site_name": "Acme Data", "author": "Equipe Acme", "language": "pt", "word_count": 1180, "schema_type": "Product" }
}
```
Regras: `source_type` ∈ `"web" | "media" | "rss"`; `chunks` é `int | null` (null quando não gerado); `page_count = 1 + nº de filhos`; `word_count` = total (raiz + filhos); `scraped_at` em UTC ISO-8601 com sufixo `Z`; `files` lista `manifest.json` por último, **após** `README.md`. O caminho em memória de `directory` (valor de retorno) usaria a raiz `output`, ex.: `output/acme.data/2026-06-29/18-42-07-plataforma-de-analytics-em-tempo-real`.

### 5.3 `MOCK_CHUNKS` — schema **exato** de cada linha do `chunks.jsonl`
Um objeto JSON por linha, **nesta ordem de chaves**:
```json
{"id":"plataforma-de-analytics-em-tempo-real-000","source":"https://acme.data/produto/analytics","source_type":"web","doc_title":"Plataforma de Analytics em Tempo Real — Acme Data","section":"Visão geral","section_index":0,"content":"A Acme Data unifica eventos de produto em dashboards em tempo real, sem necessidade de pipeline próprio...","char_count":612}
{"id":"plataforma-de-analytics-em-tempo-real-001","source":"https://acme.data/produto/analytics","source_type":"web","doc_title":"Plataforma de Analytics em Tempo Real — Acme Data","section":"Como funciona","section_index":1,"content":"Conecte suas fontes via SDK ou webhook. Os eventos são processados em streaming...","char_count":1043}
```
Regras: `id` = `{base_slug}-{idx:03d}` (3 dígitos zero-padded, global por documento); `section` é o texto do heading (conteúdo antes do 1º heading usa o título do doc); `section_index` base 0; `char_count = len(content)`. Inclua linhas do documento raiz **e** de filhos.

### 5.4 `MOCK_MARKDOWN` — `index.md` web (frontmatter YAML + corpo)
Frontmatter entre `---`, na **ordem real** de campos. Campos fixos primeiro: `title`, `source`, `source_type`. Depois, se presentes: `author`, `uploader`, `site_name`, `published`, `upload_date`, `duration`, `duration_string`, `language`, `transcript_method`, `description`, `tags`, `word_count`. Depois quaisquer outras chaves de metadata. **Sempre por último**: `extracted_at` (ISO-8601 UTC) e `generator: "scrapling-md"`. Valores vazios são **omitidos**; escalares entre **aspas duplas**; listas como bloco `- item`. Exemplo:
```markdown
---
title: "Plataforma de Analytics em Tempo Real — Acme Data"
source: "https://acme.data/produto/analytics"
source_type: "web"
author: "Equipe Acme"
site_name: "Acme Data"
published: "2026-05-14"
language: "pt"
description: "Dashboards de produto em tempo real, sem manter pipeline."
tags:
  - "analytics"
  - "tempo real"
word_count: 1180
schema_type: "Product"
extracted_at: "2026-06-29T18:42:07Z"
generator: "scrapling-md"
---

# Plataforma de Analytics em Tempo Real

A Acme Data unifica eventos de produto em dashboards em tempo real...

## Como funciona
Conecte suas fontes via SDK ou webhook...

## Preços
> 🖼️ Imagem: gráfico de planos
```

### 5.4-b `MOCK_MARKDOWN_MEDIA` — `index.md` de mídia/YouTube (frontmatter + corpo COMPLETOS)
O corpo de mídia (`_build_body`) e o frontmatter (`_build_metadata`) têm campos e seções que **devem aparecer no mock com fidelidade 1:1** — incluindo `view_count`, `webpage_url` e a seção `## Capítulos`, frequentemente esquecidos. Use este exemplo:

```markdown
---
title: "Como montar um RAG do zero"
source: "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
source_type: "media"
uploader: "Dev na Prática"
upload_date: "2026-06-20"
duration: 2832
duration_string: "47:12"
language: "pt"
transcript_method: "faster-whisper:small"
description: "Tutorial passo a passo para construir um pipeline de RAG do zero, do scraping ao retriever."
tags:
  - "rag"
  - "ia"
  - "embeddings"
view_count: 18432
webpage_url: "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
extracted_at: "2026-06-28T21:10:33Z"
generator: "scrapling-md"
---

# Como montar um RAG do zero

## Descrição
Tutorial passo a passo para construir um pipeline de RAG do zero, do scraping ao retriever.

## Capítulos
- **00:00** — Introdução
- **03:45** — O que é RAG
- **12:30** — Coletando o corpus
- **24:10** — Chunking e embeddings
- **38:02** — Montando o retriever

## Transcrição

### [00:00]
Fala pessoal, neste vídeo a gente vai montar um RAG do zero...

### [03:45]
RAG significa Retrieval-Augmented Generation, e a ideia central é...

### [12:30]
Agora vamos coletar o corpus com o scrapling_md...
```

Regras de mídia espelhadas neste mock:
- **Frontmatter:** além de `uploader`/`duration_string`/`transcript_method`/`language`/`tags`/`description`, inclua **`view_count`** (int) e **`webpage_url`** (str) como chaves extras de metadata (entram após os campos amigáveis e antes de `extracted_at`/`generator`). `upload_date` normalizado `AAAA-MM-DD`; `duration` em segundos (int) e `duration_string` `HH:MM:SS`/`MM:SS`.
- **Corpo (`_build_body`), nesta ordem:** `## Descrição` (se houver) → `## Capítulos` (de `info['chapters']`, cada item `- **mm:ss** — título`) → `## Transcrição`.
- **Variante alternativa do mock** (para validar os dois caminhos de renderização da transcrição): forneça **um segundo corpo de transcrição** que demonstre o modo **timestamps por segmento** (`--timestamps` ON, `--transcript-sections` OFF), com linhas `**[mm:ss]** texto` corridas, em vez das seções `### [mm:ss]`. Ex.:
  ```markdown
  ## Transcrição

  **[00:00]** Fala pessoal, neste vídeo a gente vai montar um RAG do zero.
  **[00:14]** Antes de começar, deixa o like e se inscreve no canal.
  **[00:31]** O primeiro passo é coletar um bom corpus de documentos.
  ```
  Use o modo seções no cenário 2 do dataset e disponibilize a variante de timestamps para exibição na Tela 3 (ver §8 / critério 5).

### 5.5 `MOCK_MARKETING` — `MARKETING.md` (seções na ordem real)
Frontmatter (`title: "Brief de marketing — Acme Data"`, `source_type: "web"`, `metadata.kind: "marketing-brief"`, `brand`, `tagline`, `pages_analyzed`, `keywords`), depois as seções: `## Visão geral da marca`; `## Propostas de valor / mensagens-chave`; `## Produtos e serviços identificados`; `## Chamadas para ação (CTAs) encontradas`; `## Palavras-chave / SEO`; `## Sugestões de copy gerada` com subseções `### Títulos de anúncio`, `### Posts para redes sociais`, `### Assuntos de e-mail`, `### Meta description sugerida`. Visão geral e copy **sempre** aparecem; seções 2–5 são condicionais. Exiba badge "brief determinístico (sem LLM)".

### 5.6 `MOCK_README` — `README.md`
Título `# {title or Scrap}`; bullets **Fonte**, **Tipo**, **Capturado em**, **Páginas**, **Palavras**; seção `## Conteúdo desta pasta` listando cada arquivo de `files` (exceto os `pages/...`) com sua descrição fixa; e ao final a linha `` `pages/` — N página(s) do site, uma por arquivo `` quando houver páginas.

### 5.7 `MOCK_DATASET` — árvore domínio → data → scrap
Use **`output`** como raiz (§5.0). Inclua **pelo menos 4 cenários completos e fiéis**, cobrindo os 3 tipos de fonte:
1. **`output/acme.data/2026-06-29/18-42-07-plataforma-de-analytics-em-tempo-real`** (web, **crawl recursivo + marketing + chunks**, 12 páginas): `index.md` = **mapa do site** (use `MOCK_SITEMAP`, ver §5.9), `pages/001..NNN`, `MARKETING.md`, `chunks.jsonl`, `README.md`, `manifest.json`.
2. **`output/youtube.com/2026-06-28/21-10-33-como-montar-um-rag-do-zero`** (media/vídeo, transcrição faster-whisper): `index.md` = `MOCK_MARKDOWN_MEDIA` (com `## Capítulos`, `view_count`, `webpage_url`, `duration_string: "47:12"`, `transcript_method: "faster-whisper:small"`, transcrição em **seções `### [mm:ss]`**), `README.md`, `manifest.json`.
3. **`output/podcast.dev.br/2026-06-27/09-05-00-devcast-episodios`** (rss, índice de feed + `pages/` com episódios transcritos, `episode_count: 10`, `metadata.author`, `metadata.feed_url`).
4. **Web simples** — **`output/blog.exemplo.com/2026-06-26/14-20-11-guia-rapido-de-markdown`** (1 página: só `index.md` + `README.md` + `manifest.json`, sem `pages/`/`MARKETING.md`/`chunks.jsonl`; `chunks: null`, `marketing: false`, `page_count: 1`) — mostra a variação mínima.

Cada nó-folha carrega seu `manifest`, lista de arquivos, e (quando aplicável) `MARKETING.md`, `chunks.jsonl`, `README.md`.

### 5.8 `MOCK_JOBS` — fila/histórico
Crie ~6 jobs cobrindo **todos** os estados: 1 **rodando** (`progress: 0.45`, `pagesCrawled: 5/12`, log ao vivo), 2 **concluídos**, 1 **erro** (ex.: timeout de rede ou faster-whisper ausente), 1 **na fila**. Cada job: `{ id, title, source, type, status, progress, startedAt, finishedAt, pagesCrawled, pagesTotal, words, chunks, options (resumo das flags), logs: [{ts, level, msg}], resultRef (aponta para nó do dataset) }`. Logs com níveis `info|warn|error` e mensagens realistas (ex.: "Detectado tipo: web (autodetect)", "BFS profundidade 2/2 — 12 páginas", "Deduplicação removeu 38 linhas de boilerplate", "Gerado chunks.jsonl (37 chunks)", "Erro: faster-whisper não instalado — instale scrapling[whisper] + ffmpeg").

### 5.9 `MOCK_SITEMAP` — corpo do `index.md` de um crawl (mapa do site, `_index_markdown`)
Para o cenário 1, o `index.md` raiz **não é a página única**, e sim o **mapa do site** gerado por `_index_markdown`: lista cada página **indentada por profundidade**, com **título, URL e contagem de palavras**. Forneça um mock fiel, ex.:
```markdown
# Mapa do site — Acme Data

- **Plataforma de Analytics em Tempo Real** — https://acme.data/produto/analytics (1180 palavras)
  - **Visão geral** — https://acme.data/produto/analytics/visao-geral (often 940 palavras)
  - **Preços** — https://acme.data/precos (612 palavras)
    - **Plano Enterprise** — https://acme.data/precos/enterprise (524 palavras)
  - **Integrações** — https://acme.data/integracoes (731 palavras)
```
A indentação (dois espaços por nível) reflete a profundidade BFS. Este corpo deve ser o que a Tela 3 mostra ao selecionar `index.md` no cenário de crawl, e cada página filha deve ser navegável a partir dele (ver §8 e critério 8).

## 6. TELA 1 — NOVO SCRAP (formulário completo)

Formulário de criação com **TODAS as opções da engine**, organizado em **cards colapsáveis** espelhando os **mesmos grupos da CLI**. Cada controle deve ter: o **tipo correto**, o **valor padrão correto**, um texto de ajuda curto (i18n) e um `<Tooltip>` mostrando o **flag CLI equivalente + o default**. Para selects fechados, exiba **exatamente** as escolhas listadas; para campos `str` de domínio aberto, use `<ComboField>` (sugestões + valor livre). O `<CliPreview>` no rodapé monta o comando em tempo real (ex.: `scrapling-md https://acme.data -r --max-depth 2 --image-mode placeholder --chunks --marketing -o output`).

> **Regra de fidelidade crítica (flags "negativas").** Várias flags LIGAM um comportamento desligado por padrão, OU desligam um padrão ligado. Adote esta convenção uniforme: **o estado padrão de todo toggle é o reflexo do default real do atributo**, e o texto de ajuda explica o comportamento padrão do sistema. **O `<CliPreview>` só inclui a flag quando o toggle muda o default** (ou seja, quando ativa a flag CLI). Exemplo: o toggle "Só conteúdo principal" começa **ligado** (default `main_content_only=True`); desligá-lo equivale a `--full-page` e aí a flag aparece no comando. Em cada item abaixo está indicado o default do toggle e a flag que ele dispara.

> **Regra de fidelidade de tipo (campos `str` livres vs. enum fechado).** Distinga corretamente:
> - **Enum fechado de verdade** (choices da CLI) → **Select/RadioGroup não-editável**: `-t/--type`, `--fetcher`, `--image-mode`.
> - **`str` livre com valores apenas sugeridos** → **`<ComboField>` editável (aceita valor livre)**: `--whisper-model` (sugestões `tiny/base/small/medium/large-v3`), `--device` (sugestões `auto/cpu/cuda`) e `whisper_compute_type` (sugestões `auto/int8/float16/int8_float16/float32`). **Não feche esses três em Select rígido** — o usuário pode digitar outros valores válidos do CTranslate2/faster-whisper.

### 6.1 Grupo "Geral"
- **`sources`** — **TextArea** multilinha (uma URL/caminho por linha). Posicional, padrão vazio. Hint: pode combinar com `--batch`.
- **`--batch`** — **TextField** (caminho de arquivo). Padrão vazio. Nota: "linhas iniciadas por `#` são ignoradas".
- **`-t/--type`** — **RadioGroup/Select** (enum fechado): `auto (autodetecta)` | `web` | `media` | `rss`. Padrão = `auto` (None).
- **`-o/--out-dir`** — **TextField**. Padrão `output`. Mostre o caminho final de exemplo (`output/{domínio}/{AAAA-MM-DD}/{HH-MM-SS}-{slug}/`). **Tooltip obrigatório** explicando os dois defaults conforme §5.0 (flag CLI `output` vs. parâmetro programático `out_dir` `dataset`).
- **`--stdout`** — **Toggle**. Padrão **off**. Imprime no terminal em vez de gravar.
- **`-v/--verbose`** — **Toggle**. Padrão **off**.
- **`timeout`** *(sem flag CLI — "usa o default da dataclass")* — **NumberField** (inteiro, segundos, min 1). Padrão `60`.

### 6.2 Grupo "Web" (realçar quando tipo = auto/web)
- **`--fetcher`** — **Select** (enum fechado): `auto` | `basic` | `stealth` | `dynamic`. Padrão `auto`. Tooltip: "`basic` é tratado como `auto`".
- **`--full-page`** → **Toggle "Só conteúdo principal"**. Padrão **ON** (`main_content_only=True`); OFF = `--full-page`.
- **`--css`** — **TextField** (seletor CSS). Padrão vazio.
- **`--image-mode`** — **RadioGroup** (enum fechado, 4 opções com descrição): `placeholder` | `describe` | `keep` | `remove`. Padrão `placeholder`.
- **`--keep-boilerplate`** → **Toggle "Remover boilerplate (nav/rodapé/menus)"**. Padrão **ON**; OFF = `--keep-boilerplate`.
- **`--no-main-content`** → **Toggle "Extração de conteúdo principal (readability)"**. Padrão **ON**; OFF = `--no-main-content`.
- **`--no-structured`** → **Toggle "Capturar dados estruturados (JSON-LD/schema.org)"**. Padrão **ON**; OFF = `--no-structured`.
- **`--keep-tracking`** → **Toggle "Remover rastreadores (utm_*, fbclid…)"**. Padrão **ON**; OFF = `--keep-tracking`.
- **`--relative-links`** → **Toggle "Converter links em absolutos"**. Padrão **ON**; OFF = `--relative-links`.

### 6.3 Grupo "Mídia / Whisper" (realçar quando tipo = media)
- **`--whisper-model`** — **`<ComboField>` editável (aceita valor livre)**: sugestões `tiny` | `base` | `small` | `medium` | `large-v3`. Padrão `small`.
- **`--device`** — **`<ComboField>` editável (aceita valor livre)**: sugestões `auto` | `cpu` | `cuda`. Padrão `auto`. (É `str` livre na engine — **não** fechar em Select rígido.)
- **`-l/--language`** — **TextField** (ex.: `pt`, `en`). Padrão vazio (auto).
- **`--prefer-subtitles`** — **Toggle**. Padrão **off**. Usar legendas existentes em vez de transcrever.
- **`--timestamps`** — **Toggle**. Padrão **off**. Inclui marcações `**[mm:ss]** texto`.
- **`--transcript-sections`** — **Toggle**. Padrão **off**. Agrupa em seções `### [mm:ss]`.
- **`--section-seconds`** — **NumberField** (inteiro, step 10, min 10). Padrão `120`. Habilitar só quando `--transcript-sections` ON.
- **`whisper_compute_type`** *(sem flag CLI — "usa o default da dataclass")* — **`<ComboField>` editável (aceita valor livre)**: sugestões `auto` | `int8` | `float16` | `int8_float16` | `float32`. Padrão `auto`. (É `str` livre do CTranslate2 — **não** descartar valores fora da lista.)

### 6.4 Grupo "Crawler recursivo" (realçar quando web)
- **`-r/--recursive`** — **Toggle**. Padrão **off**. **Mestre do grupo:** quando OFF, desabilita/colapsa os demais campos de crawl; quando ON, expande a seção.
- **`--max-depth`** — **NumberField** (inteiro, min 0). Padrão `2`.
- **`--max-pages`** — **NumberField** (inteiro, min 1). Padrão `50`.
- **`--all-domains`** → **Toggle "Restringir ao mesmo domínio"**. Padrão **ON** (`same_domain_only=True`); OFF = `--all-domains`.
- **`--url-includes`** — **TextField** (substring). Padrão vazio.
- **`--url-excludes`** — **TextField** (substring). Padrão vazio.
- **`--delay`** — **NumberField** (float, step 0.5, min 0). Padrão `0.0`.
- **`--no-dedup`** → **Toggle "Deduplicar boilerplate entre páginas"**. Padrão **ON**; OFF = `--no-dedup`.
- **`--marketing`** — **Toggle**. Padrão **off**. Gera `MARKETING.md`.
- **`include_subdomains`** *(sem flag CLI — "usa o default da dataclass")* — **Toggle**. Padrão **ON (true)**. Inclui subdomínios ao restringir por domínio.

### 6.5 Grupo "RSS / Podcast" (realçar quando rss)
- **`--rss-limit`** — **NumberField** (inteiro, min 1). Padrão `10`.
- **`--no-transcribe`** → **Toggle "Transcrever episódios"**. Padrão **ON**; OFF = `--no-transcribe` (gera só o índice do feed).

### 6.6 Grupo "Saída para RAG"
- **`--chunks`** — **Toggle**. Padrão **off**. Gera `chunks.jsonl`.
- **`--chunk-size`** — **NumberField** (inteiro, step 100, min 100). Padrão `1500`. Habilitar só quando `--chunks` ON.

### 6.7 Campos sem flag CLI (marcados como "usa o default da dataclass")
Os 3 campos sem flag CLI já estão **distribuídos nos grupos correspondentes** acima (não em uma seção separada), cada um claramente rotulado com o selo **"sem flag CLI — usa o default da dataclass"**: `timeout` (Geral, §6.1), `whisper_compute_type` (Mídia/Whisper, §6.3) e `include_subdomains` (Crawler recursivo, §6.4). Eles são **totalmente editáveis** mas **nunca** aparecem no `<CliPreview>` (não têm flag).

### 6.8 Comportamento e estados da Tela 1
- **Detecção de tipo simulada (roteador):** ao lado da primeira URL, mostrar um **badge web/media/rss** por heurística local — host de `youtube.com`/`youtu.be`/`vimeo.com`/`soundcloud.com`/`tiktok.com`/… ou extensão de áudio/vídeo (`.mp4`/`.mp3`/`.m4a`/…) → media; path terminando em `.rss`/`.xml`, contendo `/feed` ou `/rss`, ou query com `feed` → rss; senão web. Se `-t/--type` for setado, sobrepõe e mostra "forçado".
- **Validação local** (sem rede; só regex): pelo menos uma fonte OU um arquivo de lote; URLs com formato plausível. Erros inline com `aria-describedby`.
- Botão primário **"Iniciar scrap"**: cria um job (`queued`→`running`), navega para a Tela 2 e dispara a simulação de progresso (`setInterval`), atualizando contadores (páginas/palavras/chunks) até `done` (ou ocasionalmente `error`).
- Botão secundário **"Pré-visualizar comando"** (rola até o `<CliPreview>`) e botão **"Restaurar padrões"**.

## 7. TELA 2 — FILA / HISTÓRICO DE JOBS

- **Lista/tabela** de jobs (cartões empilhados no mobile). Colunas: status (badge + ícone), título, fonte (mono, truncada), tipo (web/media/rss com ícone), progresso, páginas, palavras, chunks, início/fim, ações.
- **Filtros** por status (chips: Todos / Rodando / Concluído / Erro / Na fila) e busca por texto; ordenação por data.
- **Cards-resumo de KPI no topo:** total, rodando, concluídos, erros (com cores semânticas); opcionalmente um pequeno gráfico `recharts`.
- **Job rodando:** `<ProgressBar>` animada (determinística via `setInterval` local), contador "5/12 páginas", e **painel de logs ao vivo** (mono, autoscroll simulado, níveis coloridos info/warn/error, `aria-live="polite"`). Botões **Pausar/Cancelar** (apenas mudam estado mock).
- **Job concluído:** botão **"Ver resultado"** → Tela 3 (carrega o `resultRef`). Mini-stats (palavras, páginas, chunks, tempo decorrido) e, se aplicável, badge "MARKETING".
- **Job com erro:** `<ErrorState>` com mensagem da engine (ex.: "faster-whisper não instalado") e botão **"Tentar novamente"** (re-enfileira mock); ação de remover.
- **Estados:** loading (skeletons de linhas), empty (`<EmptyState>` "Nenhum job ainda" + CTA "Novo scrap"), error (banner com retry).
- Cada linha expansível mostra o **resumo das opções** usadas (chips com as flags) e o **comando CLI** reconstruído (usando `-o output`).

## 8. TELA 3 — VISUALIZADOR DE RESULTADO

Layout de 2–3 colunas (vira abas no mobile):
- **Coluna de navegação (esquerda):** lista das páginas do crawl/feed — `index.md` (mapa do site / página única) no topo, seguido de `pages/001-…`, `pages/002-…`. Cada item mostra título + contagem de palavras. Selecionar troca o preview; inclua navegação anterior/próxima. **No cenário de crawl, `index.md` mostra o `MOCK_SITEMAP`** (mapa do site indentado por profundidade), e clicar numa linha do mapa OU num item `pages/NNN` abre a página filha correspondente — validando a navegação entre páginas exigida pelo critério 8.
- **Coluna central — preview do Markdown renderizado:** renderize o `body_markdown` com um **mini-renderer Markdown próprio e seguro** (sem libs externas, **sem** `dangerouslySetInnerHTML` com conteúdo de rede; converta manualmente um subconjunto: headings, parágrafos, listas (inclusive **listas aninhadas/indentadas** do mapa do site), links, blockquotes, tabelas, blocos de código, e o tratamento de imagem do modo escolhido — ex.: bloco `> 🖼️ Imagem: …` para `describe`/`placeholder`). **Demonstre explicitamente os dois formatos de transcrição de mídia** (do `MOCK_MARKDOWN_MEDIA` e sua variante §5.4-b): (a) seções `### [mm:ss]` quando `--transcript-sections` ON e (b) linhas `**[mm:ss]** texto` quando `--timestamps` ON — ambas devem renderizar corretamente, junto da seção `## Capítulos` (lista `- **mm:ss** — título`). Toggle **"Markdown renderizado | Markdown bruto"** (bruto = `<CodeBlock>` mono com botão copiar).
- **Painel de frontmatter:** renderize o frontmatter YAML como tabela `<KeyValue>` legível (na ordem real de campos, incluindo `view_count`/`webpage_url` no caso de mídia), com toggle para ver o YAML cru. Destaque `extracted_at` vs `scraped_at`.
- **Painel `manifest.json`:** `<CodeBlock language="json">` (indent 2), botões copiar/baixar (com toast). Indique visualmente que **`directory` é "(em memória, não gravado)"** e não o inclua no JSON. Acima, "cards" legíveis: tipo, páginas, palavras, chunks, marketing (sim/não), gerado por. Liste os **arquivos gerados** (`files`).
- **Estados:** loading (skeleton de documento), empty ("Selecione uma página"), error ("Falha ao carregar o resultado").

## 9. TELA 4 — NAVEGADOR DO DATASET

- **Nota de raiz:** no topo, uma nota informativa (i18n) explicando que a raiz exibida é `output` (default da flag CLI) e que o parâmetro programático `out_dir` da biblioteca usa `dataset` — conforme §5.0.
- **Árvore à esquerda** (`<Tree>`/`<TreeNode>`): `output → domínio → AAAA-MM-DD → HH-MM-SS-slug`, expansível, com ícones por tipo de fonte, refletindo o layout real de pastas. Selecionar um scrap abre seu conteúdo à direita.
- **Busca global** (campo com `Search`): filtra a árvore por domínio/título/slug e destaca correspondências. Estado empty de busca ("Nenhum scrap corresponde a '…'").
- **Painel de conteúdo (direita) com abas** para os arquivos do scrap selecionado:
  - **README.md** (renderizado): título, bullets Fonte/Tipo/Capturado em/Páginas/Palavras, e seção "## Conteúdo desta pasta" listando cada arquivo com sua descrição fixa (e a linha `pages/` — N página(s) quando houver).
  - **MARKETING.md** (renderizado, quando existir): todas as seções na ordem real (visão geral, propostas de valor, produtos/serviços, CTAs, palavras-chave/SEO, copy gerada com as 4 subseções). Badge "brief determinístico (sem LLM)".
  - **chunks.jsonl** (quando existir): **lista de cartões de chunk** (id, section, section_index, char_count, preview do content) **e** um toggle para ver o JSONL cru (uma linha por objeto, mono). Contador "37 chunks" e, opcionalmente, mini-gráfico recharts de char_count por chunk ou chunks por seção.
  - **manifest.json** e **index.md / pages/**: reaproveite os visualizadores da Tela 3 (inclui o mapa do site no cenário de crawl e a transcrição com capítulos/seções no cenário de mídia).
- **Mapa de arquivos da pasta:** cartão lateral listando os arquivos presentes (index.md, pages/, MARKETING.md, chunks.jsonl, README.md, manifest.json) com ícone e descrição, refletindo exatamente `manifest.files`.
- **Estados:** loading (skeleton de árvore), empty ("Dataset vazio — faça seu primeiro scrap"), error.

## 10. ESTADOS TRANSVERSAIS (aplicar em todas as telas)
- **Loading:** `<Skeleton>` com `animate-pulse`; nunca spinners de página inteira para conteúdo já navegável.
- **Empty:** `<EmptyState>` com ícone, título, descrição e CTA acionável.
- **Error:** `<ErrorState>` com `AlertTriangle`, mensagem clara e botão de retry (mock).
- **Progresso:** barra determinística + texto "x/y" + `aria-live`.
- **Vazio de busca/filtro:** mensagem específica com a query.
- **Feedback de cópia:** micro-toast "Copiado" (PT) / "Copied" (EN) ao copiar JSON/YAML/comando.

## 11. QUALIDADE DE CÓDIGO
- Organizado em seções comentadas (constantes/i18n/dados fictícios → hooks/estado → componentes utilitários → telas → App), com comentários curtos em português marcando cada tela e cada grupo de opções.
- Sem warnings óbvios (keys, deps de `useEffect`, cleanup de timers). Responsivo mobile-first. Props bem nomeadas.

## 12. CRITÉRIOS DE ACEITE (verificáveis — o resultado só está pronto se TODOS passam)

1. **Arquivo único** React com `export default function App()` que **renderiza sem erros** como artifact, usando apenas `react` + `lucide-react` (+ `recharts` opcional), Tailwind e **zero chamadas de rede** (sem imagens remotas).
2. **Sidebar** com 4 itens navegáveis; o item ativo é destacado com a cor de acento; trocar de tela não recarrega dados.
3. **Tema claro/escuro** alterna por toggle manual e afeta toda a UI mantendo contraste AA (sem texto ilegível em nenhum modo).
4. **Idioma PT/EN** alterna por toggle e troca **100% da chrome**; nenhuma string de interface hard-coded fora de `I18N`; identificadores técnicos preservados.
5. **Cobertura 1:1 do inventário na Tela 1:** todas as 36 opções presentes — incluindo as 3 sem flag CLI distribuídas nos grupos certos (`timeout=60` em Geral, `whisper_compute_type=auto` em Mídia, `include_subdomains=true` em Crawler) — cada uma no grupo correto, com **tipo de controle e default corretos**. **Enum fechado** (`-t/--type`, `--fetcher`, `--image-mode`) usa Select/RadioGroup rígido com **exatamente** as escolhas listadas; **`str` livre** (`--whisper-model`, `--device`, `whisper_compute_type`) usa **`<ComboField>` editável que aceita valor digitado fora da lista**. O **sentido das flags negativas** é correto (toggles no default certo).
6. O **`<CliPreview>`** se atualiza ao vivo, inclui cada flag **somente quando ela altera o default** (semântica correta das flags "negativas"), usa `-o output` por padrão, e **nunca** emite os 3 campos sem flag CLI.
7. **Tela 2** mostra os 4 estados (rodando/concluído/erro/na fila), barra de progresso animada localmente, logs ao vivo com níveis, contadores e KPIs, filtros funcionando; "Iniciar scrap" cria um job e leva à fila; timers são limpos no cleanup.
8. **Tela 3** renderiza Markdown (com alternância renderizado/bruto), frontmatter na ordem real, **navegação entre páginas do crawl a partir do mapa do site (`MOCK_SITEMAP`) e da lista `pages/`**, e `manifest.json` com `directory` marcado como "(em memória, não gravado)" e ausente do JSON. **Demonstra visualmente** as duas formas de transcrição de mídia (seções `### [mm:ss]` e timestamps `**[mm:ss]**`) e a seção `## Capítulos`.
9. **Tela 4** mostra a árvore `output/domínio/data/scrap` com a nota dos dois defaults (§5.0), busca funcional, e abas para README.md, MARKETING.md (seções na ordem real), chunks.jsonl (cartões + cru) e manifest.json.
10. **Fidelidade dos schemas:** `manifest.json`, cada linha de `chunks.jsonl`, o frontmatter (web **e** mídia, este com `view_count`/`webpage_url`/`## Capítulos`), as seções do `MARKETING.md`, o `README.md`, o `MOCK_SITEMAP`, o layout de pastas (raiz `output`) e a regra do `pages/` usam exatamente os campos, ordem, tipos e formatos da Seção 5 (datas UTC com `Z`, `id` zero-padded de 3 dígitos, `source_type` ∈ web/media/rss, `chunks` nullable, `manifest.json` por último em `files`, etc.).
11. **Dados fictícios coerentes:** os 4 cenários (web simples; web crawl com marketing+chunks e mapa do site; vídeo do YouTube transcrito com capítulos/seções; feed RSS de podcast) aparecem de ponta a ponta — em Jobs, Resultado e Dataset — sem contradições entre manifest, arquivos listados e conteúdo exibido, e **todos sob a raiz `output`**.
12. **Acessibilidade:** todo controle com rótulo associado, foco visível, navegação por teclado, ícones-botão/toggles/abas com `aria`, progresso/status com `aria-live`, contraste AA em ambos os temas.
13. **Estados** loading/empty/error implementados em todas as telas e coerentes com o design system (cores semânticas âmbar/verde/vermelho/slate).
14. **Microinterações presentes:** hovers, transições, spinner/pulse em "running", progress animada, toasts de cópia.

**Entregue agora apenas o código do artifact React, completo e pronto para renderizar**, com os blocos de dados fictícios (`MOCK_JOBS`, `MOCK_DATASET`, `MOCK_MANIFEST`, `MOCK_CHUNKS`, `MOCK_MARKETING`, `MOCK_MARKDOWN`, `MOCK_MARKDOWN_MEDIA`, `MOCK_README`, `MOCK_SITEMAP`) e o dicionário `I18N` embutidos, comentários sucintos marcando cada tela e cada grupo de opções, e nada além do componente.

# scrapling-orcamento

**Enumera todas as variações de um formulário de orçamento (calculadora web em
JavaScript) e grava cada combinação em uma planilha `.xlsx`.**

Usa um navegador real (Playwright) para: abrir o portal, **descobrir
automaticamente** os campos do formulário (selects, radios, checkboxes),
enumerar o **produto cartesiano** das opções, ler o **preço/resultado** de cada
combinação e exportar uma linha por variação.

## Instalação

```bash
pip install "scrapling[orcamento]"     # playwright + openpyxl
playwright install chromium            # baixa o Chromium (uma vez)
```

> Em ambientes com o Chromium pré-instalado (ex.: Claude Code na web), o
> `playwright install` não é necessário — a ferramenta localiza o navegador
> automaticamente em `/opt/pw-browsers`.

## Uso

### 1) Inspecionar o formulário (recomendado antes de tudo)

```bash
scrapling-orcamento https://orcamento.exemplo.com/ --inspect
```

Lista todos os campos e opções encontrados, o **total de combinações**
possíveis, e os **candidatos a elemento de preço** (marcados com ★). Exemplo:

```
=== Campos do formulário (4 no total, 3 enumeráveis) ===
  [select]   Produto (produto): 3 opções → Plano Básico=basico, Plano Pro=pro, ...
  [radio]    Periodicidade (periodo): 2 opções → Mensal=mensal, Anual=anual
  [checkbox] Suporte premium (suporte): 2 opções → não=off, sim=on
  [number]   Usuários (usuarios) valor='5' (não enumerado)

>>> Total de combinações possíveis: 12

=== Candidatos a resultado/preço encontrados ===
  ★ 'R$ 500,00'  #total
```

### 2) Rodar a enumeração completa → planilha

```bash
scrapling-orcamento https://orcamento.exemplo.com/ \
    -o orcamentos.xlsx \
    --result-selector "#total" \
    --wait 500 --csv
```

Cada linha da planilha tem: **uma coluna por campo do formulário** + o(s)
**resultado(s)** de preço + **`capturado_em`** (timestamp). Exemplo:

| Produto | Periodicidade | Suporte premium | Usuários | resultado_#total | capturado_em |
|---|---|---|---|---|---|
| Plano Básico | Mensal | não | 5 | R$ 500,00 | 2026-07-04 06:17:34 |
| Plano Básico | Anual | sim | 5 | R$ 4950,00 | 2026-07-04 06:17:35 |
| Plano Pro | Anual | sim | 5 | R$ 12150,00 | ... |

### Opções principais

| Opção | Descrição |
|---|---|
| `--inspect` | Só descobre e lista os campos/opções (não enumera). |
| `-o, --out` | Arquivo `.xlsx` de saída (padrão `orcamentos.xlsx`). |
| `--csv` | Gera também um `.csv` (UTF-8 BOM, amigável ao Excel). |
| `--result-selector` | CSS do elemento de preço. **Pode repetir** para vários resultados. Sem isto, usa heurística (detecta `R$`, id/classe com total/valor/preço). |
| `--calculate-selector` | CSS de um botão "Calcular" a clicar após cada combinação (se o portal não recalcular sozinho). |
| `--limit-per-field N` | Amostra no máximo N opções por campo (reduz combinações). |
| `--max-combos N` | Teto de combinações (padrão 500). Acima disso, trunca e avisa. |
| `--wait MS` | Espera após aplicar cada combinação (padrão 400ms). |
| `--networkidle` | Aguarda a rede ficar ociosa após cada mudança (portais que consultam API). |
| `--delay S` | Atraso extra entre combinações (scraping educado). |
| `--headed` | Abre o navegador visível (depuração). |

## Como funciona

1. **Descoberta:** injeta JS que marca cada controle com `data-orc-id` e extrai
   rótulo (via `<label>`, `<legend>`, `aria-label` ou `name`), tipo e opções.
2. **Enumeração:** produto cartesiano dos campos enumeráveis (select/radio/
   checkbox). Campos numéricos/texto são registrados com o valor padrão como
   coluna constante (não enumerados — use o portal para variá-los, ou peça
   suporte a ranges).
3. **Aplicação:** para cada combinação, seleciona/marca as opções e dispara os
   eventos `change`; opcionalmente clica no botão calcular e espera.
4. **Leitura:** lê o(s) `--result-selector`; sem eles, detecta valores
   monetários e campos de total por heurística.
5. **Exportação:** grava `.xlsx` (cabeçalho em negrito, painel congelado,
   colunas dimensionadas) e, com `--csv`, também CSV.

## Como biblioteca

```python
from scrapling_md.orcamento import scrape, write_xlsx

rows, columns, fields = scrape(
    "https://orcamento.exemplo.com/",
    result_selectors=["#total"],
    wait_ms=500,
)
write_xlsx(rows, columns, "orcamentos.xlsx")
```

## Limites e cuidados

- **Explosão combinatória:** o total cresce multiplicando as opções de cada
  campo. Use `--inspect` para ver o total antes, e `--limit-per-field`/
  `--max-combos` para conter.
- **Campos dependentes:** se um campo só aparece após escolher outro (ex.:
  subopções condicionais), a descoberta inicial pode não vê-lo; rode `--inspect`
  e, se necessário, ajuste a estratégia.
- **Respeite os termos do site** e use `--delay` para não sobrecarregar o portal.

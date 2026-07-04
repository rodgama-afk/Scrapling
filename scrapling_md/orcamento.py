"""Scraper de portais de orçamento (formulários JS) → planilha de variações.

Abre o portal com um navegador real (Playwright), descobre automaticamente os
campos do formulário (selects, radios, checkboxes), enumera o produto cartesiano
das opções, lê o preço/resultado de cada combinação e grava uma planilha
``.xlsx`` (uma linha por variação).

Uso típico:

    # 1) Inspecionar a estrutura do formulário (sem enumerar)
    scrapling-orcamento https://orcamento.exemplo.com/ --inspect

    # 2) Rodar a enumeração completa gravando a planilha
    scrapling-orcamento https://orcamento.exemplo.com/ -o orcamentos.xlsx \
        --result-selector "#total" --wait 500
"""

from __future__ import annotations

import argparse
import csv
import glob
import itertools
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# JS injetado no navegador
# ---------------------------------------------------------------------------

# Descobre os campos do formulário e marca cada controle com data-orc-id para
# que possamos selecioná-lo de forma estável depois.
_DISCOVER_JS = r"""
() => {
  let n = 0;
  const tag = (el) => { const id = 'orc-' + (n++); el.setAttribute('data-orc-id', id); return id; };
  const labelFor = (el) => {
    if (el.id) {
      const l = document.querySelector('label[for="' + (window.CSS && CSS.escape ? CSS.escape(el.id) : el.id) + '"]');
      if (l && l.innerText.trim()) return l.innerText.trim();
    }
    const p = el.closest('label');
    if (p && p.innerText.trim()) return p.innerText.trim();
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    const fs = el.closest('fieldset');
    if (fs) { const lg = fs.querySelector('legend'); if (lg && lg.innerText.trim()) return lg.innerText.trim(); }
    return (el.name || el.id || '').trim();
  };
  const out = [];
  // Selects
  document.querySelectorAll('select').forEach((s, i) => {
    if (s.disabled) return;
    const id = tag(s);
    const options = [...s.options].filter(o => !o.disabled).map(o => ({ value: o.value, label: (o.textContent || '').trim() }));
    if (options.length) out.push({ kind: 'select', orc: id, name: s.name || s.id || ('select' + i), label: labelFor(s) || s.name || ('select' + i), options });
  });
  // Radios agrupados por name
  const groups = {};
  document.querySelectorAll('input[type=radio]').forEach(r => {
    if (r.disabled) return;
    (groups[r.name || ('_r' + tag(r))] = groups[r.name] || []).push(r);
  });
  Object.entries(groups).forEach(([name, els]) => {
    const options = els.map(r => ({ value: r.value, label: labelFor(r) || r.value, orc: tag(r) }));
    out.push({ kind: 'radio', name, label: (els[0] && els[0].closest('fieldset') && els[0].closest('fieldset').querySelector('legend') ? els[0].closest('fieldset').querySelector('legend').innerText.trim() : name), options });
  });
  // Checkboxes (cada um vira um campo booleano)
  document.querySelectorAll('input[type=checkbox]').forEach((c, i) => {
    if (c.disabled) return;
    const id = tag(c);
    out.push({ kind: 'checkbox', orc: id, name: c.name || c.id || ('chk' + i), label: labelFor(c) || c.name || ('chk' + i),
               options: [{ value: 'off', label: 'não' }, { value: 'on', label: 'sim' }] });
  });
  // Inputs numéricos (registrados, não enumerados por padrão)
  document.querySelectorAll('input[type=number]').forEach((nu, i) => {
    if (nu.disabled) return;
    const id = tag(nu);
    out.push({ kind: 'number', orc: id, name: nu.name || nu.id || ('num' + i), label: labelFor(nu) || nu.name,
               min: nu.min, max: nu.max, step: nu.step, value: nu.value });
  });
  return out;
}
"""

# Coleta candidatos a "resultado" (preço): elementos-folha com padrão de moeda
# ou cujo id/classe sugira total/valor/preço.
_READ_JS = r"""
() => {
  const cur = /R\$\s*[\d.]*\d(?:[.,]\d{1,2})?|\b\d{1,3}(?:\.\d{3})*,\d{2}\b/;
  const kw = /(total|valor|preco|preço|price|subtotal|amount|result)/i;
  const hits = [];
  document.querySelectorAll('body *').forEach(el => {
    if (el.children.length) return;                 // só folhas
    const t = (el.textContent || '').trim();
    if (!t || t.length > 60) return;
    const idcls = (el.id || '') + ' ' + (typeof el.className === 'string' ? el.className : '');
    if (cur.test(t) || (kw.test(idcls) && /\d/.test(t))) {
      hits.push({ text: t, id: el.id || '', cls: (typeof el.className === 'string' ? el.className : ''), key: kw.test(idcls) });
    }
  });
  return hits;
}
"""


# ---------------------------------------------------------------------------
# Navegador
# ---------------------------------------------------------------------------
def _chromium_executable() -> Optional[str]:
    """Localiza um Chromium pré-instalado (ambientes sem download do Playwright)."""
    for pattern in (
        "/opt/pw-browsers/chromium-*/chrome-linux/chrome",
        "/opt/pw-browsers/chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
        "/opt/pw-browsers/chromium_headless_shell-*/chrome-linux/headless_shell",
    ):
        found = sorted(glob.glob(pattern))
        if found:
            return found[0]
    return None


def _launch(playwright, headless: bool = True):
    """Lança o Chromium, com fallback para o executável pré-instalado."""
    try:
        return playwright.chromium.launch(headless=headless)
    except Exception:
        exe = _chromium_executable()
        if not exe:
            raise
        return playwright.chromium.launch(headless=headless, executable_path=exe)


# ---------------------------------------------------------------------------
# Descoberta e enumeração
# ---------------------------------------------------------------------------
def discover_fields(page) -> List[Dict[str, Any]]:
    """Retorna a lista de campos do formulário descobertos na página."""
    return page.evaluate(_DISCOVER_JS)


def enumerable_fields(fields: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Filtra os campos que geram variações (select, radio, checkbox)."""
    return [f for f in fields if f["kind"] in ("select", "radio", "checkbox")]


def _field_choices(field: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Normaliza as opções de um campo em 'escolhas' aplicáveis."""
    choices = []
    for opt in field["options"]:
        choices.append({
            "field_label": field["label"],
            "field_name": field["name"],
            "kind": field["kind"],
            "value": opt["value"],
            "label": opt["label"],
            "orc": field.get("orc"),          # select/checkbox: id do controle
            "opt_orc": opt.get("orc"),        # radio: id da opção específica
        })
    return choices


def build_combinations(
    fields: List[Dict[str, Any]],
    limit_per_field: int = 0,
    max_combos: int = 500,
) -> Tuple[List[List[Dict[str, Any]]], int, bool]:
    """Monta o produto cartesiano das opções. Retorna (combos, total, truncado)."""
    enum = enumerable_fields(fields)
    per_field = []
    total = 1
    for f in enum:
        choices = _field_choices(f)
        if limit_per_field and len(choices) > limit_per_field:
            choices = choices[:limit_per_field]
        per_field.append(choices)
        total *= max(1, len(choices))

    combos: List[List[Dict[str, Any]]] = []
    truncated = False
    for combo in itertools.product(*per_field) if per_field else []:
        combos.append(list(combo))
        if len(combos) >= max_combos:
            truncated = total > len(combos)
            break
    return combos, total, truncated


# ---------------------------------------------------------------------------
# Aplicação e leitura
# ---------------------------------------------------------------------------
def apply_combination(page, combo: List[Dict[str, Any]]) -> None:
    """Aplica uma combinação de escolhas ao formulário."""
    for choice in combo:
        sel = f'[data-orc-id="{choice["orc"]}"]' if choice.get("orc") else None
        try:
            if choice["kind"] == "select":
                page.select_option(sel, value=choice["value"])
            elif choice["kind"] == "radio":
                page.check(f'[data-orc-id="{choice["opt_orc"]}"]')
            elif choice["kind"] == "checkbox":
                if choice["value"] == "on":
                    page.check(sel)
                else:
                    page.uncheck(sel)
        except Exception:
            # Campo pode ter sumido por re-render; segue para os demais.
            continue


def read_result(page, result_selectors: Optional[List[str]] = None) -> Dict[str, Any]:
    """Lê o(s) valor(es) de resultado. Usa seletores dados ou heurística."""
    result: Dict[str, Any] = {}
    if result_selectors:
        for i, sel in enumerate(result_selectors):
            try:
                el = page.query_selector(sel)
                result[f"resultado_{sel}"] = el.inner_text().strip() if el else ""
            except Exception:
                result[f"resultado_{sel}"] = ""
        return result

    # Heurística: procura valores monetários / campos de total.
    try:
        hits = page.evaluate(_READ_JS)
    except Exception:
        hits = []
    keyed = [h for h in hits if h.get("key")]
    best = (keyed or hits)
    result["preco_detectado"] = best[0]["text"] if best else ""
    # Junta todos os valores distintos encontrados (para conferência).
    seen, todos = set(), []
    for h in hits:
        t = h["text"]
        if t not in seen:
            seen.add(t)
            todos.append(t)
    result["precos_encontrados"] = " | ".join(todos)
    return result


# ---------------------------------------------------------------------------
# Orquestração
# ---------------------------------------------------------------------------
def scrape(
    url: str,
    *,
    result_selectors: Optional[List[str]] = None,
    calculate_selector: Optional[str] = None,
    limit_per_field: int = 0,
    max_combos: int = 500,
    wait_ms: int = 400,
    networkidle: bool = False,
    headless: bool = True,
    delay: float = 0.0,
    verbose: bool = True,
) -> Tuple[List[Dict[str, Any]], List[str], List[Dict[str, Any]]]:
    """Executa o scraping e retorna (linhas, colunas, campos_descobertos)."""
    from playwright.sync_api import sync_playwright

    rows: List[Dict[str, Any]] = []
    with sync_playwright() as p:
        browser = _launch(p, headless=headless)
        page = browser.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        if networkidle:
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass

        fields = discover_fields(page)
        enum = enumerable_fields(fields)
        combos, total, truncated = build_combinations(fields, limit_per_field, max_combos)

        if verbose:
            print(f"[orcamento] {len(enum)} campos enumeráveis, {total} combinações possíveis"
                  f"{' (truncado para ' + str(len(combos)) + ')' if truncated else ''}.",
                  file=sys.stderr)

        # Campos fixos (numéricos/texto) são registrados como colunas constantes.
        fixed = {f["label"]: f.get("value", "") for f in fields if f["kind"] == "number"}

        for i, combo in enumerate(combos, 1):
            apply_combination(page, combo)
            if calculate_selector:
                try:
                    page.click(calculate_selector, timeout=5000)
                except Exception:
                    pass
            if networkidle:
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:
                    pass
            if wait_ms:
                page.wait_for_timeout(wait_ms)

            row: Dict[str, Any] = {}
            for choice in combo:
                row[choice["field_label"]] = choice["label"]
            row.update(fixed)
            row.update(read_result(page, result_selectors))
            row["capturado_em"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            rows.append(row)
            if verbose and (i % 25 == 0 or i == len(combos)):
                print(f"[orcamento] {i}/{len(combos)} variações...", file=sys.stderr)
            if delay:
                page.wait_for_timeout(int(delay * 1000))

        browser.close()

    columns = _ordered_columns(rows)
    return rows, columns, fields


def _ordered_columns(rows: List[Dict[str, Any]]) -> List[str]:
    """Mantém a ordem de primeira aparição das colunas ao longo das linhas."""
    cols: List[str] = []
    for row in rows:
        for k in row:
            if k not in cols:
                cols.append(k)
    return cols


# ---------------------------------------------------------------------------
# Saída
# ---------------------------------------------------------------------------
def write_xlsx(rows: List[Dict[str, Any]], columns: List[str], path: str) -> str:
    """Grava as linhas em uma planilha .xlsx."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    ws.title = "Orçamentos"
    ws.append(columns)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append([row.get(c, "") for c in columns])
    ws.freeze_panes = "A2"
    for i, col in enumerate(columns, 1):
        width = max(len(str(col)), *(len(str(r.get(col, ""))) for r in rows)) if rows else len(col)
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(max(width + 2, 10), 60)
    wb.save(path)
    return path


def write_csv(rows: List[Dict[str, Any]], columns: List[str], path: str) -> str:
    """Grava as linhas em CSV (UTF-8 com BOM, amigável ao Excel)."""
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in columns})
    return path


def inspect(url: str, *, headless: bool = True, networkidle: bool = False) -> List[Dict[str, Any]]:
    """Apenas descobre e retorna os campos do formulário (modo --inspect)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = _launch(p, headless=headless)
        page = browser.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        if networkidle:
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
        fields = discover_fields(page)
        candidates = []
        try:
            candidates = page.evaluate(_READ_JS)
        except Exception:
            pass
        browser.close()
    _print_inspection(fields, candidates)
    return fields


def _print_inspection(fields: List[Dict[str, Any]], candidates: List[Dict[str, Any]]) -> None:
    enum = enumerable_fields(fields)
    total = 1
    for f in enum:
        total *= max(1, len(f["options"]))
    print(f"\n=== Campos do formulário ({len(fields)} no total, {len(enum)} enumeráveis) ===")
    for f in fields:
        if f["kind"] in ("select", "radio", "checkbox"):
            opts = ", ".join(f'{o["label"]}={o["value"]}' for o in f["options"][:12])
            more = "" if len(f["options"]) <= 12 else f" (+{len(f['options']) - 12})"
            print(f"  [{f['kind']}] {f['label']} ({f['name']}): {len(f['options'])} opções → {opts}{more}")
        else:
            print(f"  [{f['kind']}] {f['label']} ({f['name']}) valor={f.get('value')!r} (não enumerado)")
    print(f"\n>>> Total de combinações possíveis: {total}")
    if candidates:
        print("\n=== Candidatos a resultado/preço encontrados ===")
        for c in candidates[:15]:
            tag = "★" if c.get("key") else " "
            ref = f'#{c["id"]}' if c["id"] else (f'.{c["cls"].split()[0]}' if c["cls"] else "")
            print(f"  {tag} {c['text']!r}  {ref}")
        print("\n(use --result-selector com o CSS do elemento de preço correto)")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scrapling-orcamento",
        description="Enumera todas as variações de um formulário de orçamento e grava em planilha.",
    )
    p.add_argument("url", help="URL do portal de orçamento.")
    p.add_argument("-o", "--out", default="orcamentos.xlsx", help="Arquivo .xlsx de saída (padrão: orcamentos.xlsx).")
    p.add_argument("--csv", action="store_true", help="Gera também um .csv ao lado do .xlsx.")
    p.add_argument("--inspect", action="store_true", help="Só descobre e lista os campos/opções (não enumera).")
    p.add_argument("--result-selector", action="append", default=None,
                   help="CSS do elemento de preço/resultado (pode repetir). Sem isto, usa heurística.")
    p.add_argument("--calculate-selector", default=None, help="CSS de um botão 'Calcular' a clicar após cada combinação.")
    p.add_argument("--limit-per-field", type=int, default=0, help="Máximo de opções por campo (amostragem).")
    p.add_argument("--max-combos", type=int, default=500, help="Teto de combinações (padrão: 500).")
    p.add_argument("--wait", type=int, default=400, help="Espera (ms) após aplicar cada combinação (padrão: 400).")
    p.add_argument("--networkidle", action="store_true", help="Aguarda a rede ficar ociosa após cada mudança.")
    p.add_argument("--delay", type=float, default=0.0, help="Atraso adicional (s) entre combinações.")
    p.add_argument("--headed", action="store_true", help="Abre o navegador visível (padrão: headless).")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    headless = not args.headed

    if args.inspect:
        inspect(args.url, headless=headless, networkidle=args.networkidle)
        return 0

    rows, columns, _ = scrape(
        args.url,
        result_selectors=args.result_selector,
        calculate_selector=args.calculate_selector,
        limit_per_field=args.limit_per_field,
        max_combos=args.max_combos,
        wait_ms=args.wait,
        networkidle=args.networkidle,
        headless=headless,
        delay=args.delay,
    )
    if not rows:
        print("[orcamento] Nenhuma variação capturada (o formulário tem campos enumeráveis?).", file=sys.stderr)
        return 1

    xlsx_path = write_xlsx(rows, columns, args.out)
    print(f"[orcamento] Planilha gravada: {xlsx_path} ({len(rows)} variações, {len(columns)} colunas)", file=sys.stderr)
    if args.csv:
        csv_path = args.out.rsplit(".", 1)[0] + ".csv"
        write_csv(rows, columns, csv_path)
        print(f"[orcamento] CSV gravado: {csv_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

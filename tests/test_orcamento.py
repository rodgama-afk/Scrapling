"""Testes da lógica do scraper de orçamentos (sem navegador)."""

import os

from scrapling_md.orcamento import (
    _field_choices,
    _ordered_columns,
    build_combinations,
    enumerable_fields,
    write_csv,
    write_xlsx,
)

FIELDS = [
    {"kind": "select", "orc": "orc-0", "name": "produto", "label": "Produto",
     "options": [{"value": "b", "label": "Básico"}, {"value": "p", "label": "Pro"}]},
    {"kind": "radio", "name": "periodo", "label": "Período",
     "options": [{"value": "m", "label": "Mensal", "orc": "orc-1"},
                 {"value": "a", "label": "Anual", "orc": "orc-2"}]},
    {"kind": "checkbox", "orc": "orc-3", "name": "suporte", "label": "Suporte",
     "options": [{"value": "off", "label": "não"}, {"value": "on", "label": "sim"}]},
    {"kind": "number", "orc": "orc-4", "name": "usuarios", "label": "Usuários", "value": "5"},
]


def test_enumerable_fields_excludes_number():
    enum = enumerable_fields(FIELDS)
    assert [f["kind"] for f in enum] == ["select", "radio", "checkbox"]


def test_field_choices_structure():
    choices = _field_choices(FIELDS[1])  # radio
    assert len(choices) == 2
    assert choices[0]["opt_orc"] == "orc-1"
    assert choices[0]["kind"] == "radio"
    assert choices[0]["field_label"] == "Período"


def test_build_combinations_full():
    combos, total, truncated = build_combinations(FIELDS)
    assert total == 8  # 2 * 2 * 2
    assert len(combos) == 8
    assert truncated is False
    # cada combinação tem uma escolha por campo enumerável
    assert all(len(c) == 3 for c in combos)


def test_build_combinations_truncation_and_limit():
    combos, total, truncated = build_combinations(FIELDS, max_combos=5)
    assert total == 8 and len(combos) == 5 and truncated is True

    combos2, total2, _ = build_combinations(FIELDS, limit_per_field=1)
    assert total2 == 1 and len(combos2) == 1  # 1 opção por campo


def test_ordered_columns_preserves_first_seen():
    rows = [{"a": 1, "b": 2}, {"b": 3, "c": 4}]
    assert _ordered_columns(rows) == ["a", "b", "c"]


def test_write_xlsx_and_csv(tmp_path):
    rows = [
        {"Produto": "Básico", "Período": "Mensal", "resultado_#total": "R$ 500,00"},
        {"Produto": "Pro", "Período": "Anual", "resultado_#total": "R$ 12000,00"},
    ]
    cols = _ordered_columns(rows)

    xlsx = str(tmp_path / "orc.xlsx")
    write_xlsx(rows, cols, xlsx)
    assert os.path.isfile(xlsx)
    from openpyxl import load_workbook

    ws = load_workbook(xlsx).active
    values = list(ws.iter_rows(values_only=True))
    assert values[0] == ("Produto", "Período", "resultado_#total")
    assert values[1][0] == "Básico" and values[2][2] == "R$ 12000,00"

    csv_path = str(tmp_path / "orc.csv")
    write_csv(rows, cols, csv_path)
    content = open(csv_path, encoding="utf-8-sig").read()
    assert "Produto,Período,resultado_#total" in content
    assert "Básico" in content and "Pro" in content

"""Выгрузка агрегатов для инфографики из БД → docs/infographics/data.json.

    python docs/infographics/extract.py [путь к БД]

Все суммы — в млрд руб., уровень бюджета — `cons_subject` (консолидированный бюджет
субъекта без ТГВФ). Последний полный год и дата последнего среза определяются по БД
и записываются в `meta`; постеры берут периоды оттуда.
"""

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_DB = ROOT / "data" / "db" / "roskazna_kbs.duckdb"
OUT = HERE / "data.json"

LEVEL = "cons_subject"
FIRST_YEAR = 2005  # первый год с годовым отчётом ф. 0503317
HEATMAP_YEARS = 20  # сколько полных лет показывает тепловая карта по месяцам

# Итоги каждого предпочтительного отчёта ф. 0503317 на уровне LEVEL — те же правила поиска
# итоговых строк, что в витрине v_0503317_totals (sql/views.sql), но без ТГВФ.
TOTALS_SQL = f"""
CREATE OR REPLACE TEMP TABLE tot AS
WITH t AS (
    SELECT l.report_id, v.measure, v.value,
           CASE
               WHEN l.section = 'income' AND (l.kbk_code LIKE '850%'
                    OR (l.is_total_marker AND l.name ILIKE 'доходы%' AND coalesce(l.kbk_code, '') NOT LIKE '870%'))
                   THEN 'income'
               WHEN l.section = 'expense' AND (l.rzpr_code = '9600'
                    OR (l.is_total_marker AND l.name ILIKE 'расходы%' AND l.rzpr_code IS NULL))
                   THEN 'expense'
           END AS kind
    FROM v_line l
    JOIN value v USING (line_id)
    WHERE l.form_code = '0503317' AND l.section IN ('income', 'expense') AND v.budget_level = '{LEVEL}'
      AND (l.is_total_marker OR l.kbk_code LIKE '850%' OR l.rzpr_code = '9600')
)
SELECT r.report_date, r.period_year, r.period_months, r.territory_code,
       max(value) FILTER (WHERE kind = 'income'  AND measure = 'executed') / 1e9 AS inc,
       max(value) FILTER (WHERE kind = 'expense' AND measure = 'executed') / 1e9 AS exp,
       max(value) FILTER (WHERE kind = 'expense' AND measure = 'approved') / 1e9 AS exp_a
FROM v_report r
JOIN t USING (report_id)
WHERE r.form_code = '0503317' AND r.is_preferred AND coalesce(r.activity, '') <> 'income_generating'
  AND kind IS NOT NULL
GROUP BY ALL
"""

INCOME_CODES = """(kbk_code LIKE '1__00000000000000' OR kbk_code LIKE '2__00000000000000'
    OR kbk_code IN ('10101000000000110', '10102000010000110', '20210000000000150',
                    '20220000000000150', '20230000000000150', '20240000000000150'))"""


def r3(x) -> float | None:
    return None if x is None else round(float(x), 3)


def extract(db: Path = DEFAULT_DB) -> dict:
    import duckdb

    con = duckdb.connect(str(db), read_only=True)
    con.sql(TOTALS_SQL)
    # fetchall, а не fetchone: у отношений DuckDB fetchone есть не во всех версиях
    year = con.sql("SELECT max(period_year) FROM tot WHERE territory_code = '95' AND period_months = 12").fetchall()[0][0]
    cur: datetime.date = con.sql("SELECT max(report_date) FROM tot WHERE territory_code = '95'").fetchall()[0][0]
    d_year = datetime.date(year + 1, 1, 1)
    d_prev = cur.replace(year=cur.year - 1)
    dates = sorted({d_year, cur, d_prev})
    date_list = ", ".join(f"DATE '{d}'" for d in dates)

    out: dict = {"meta": {"year": year, "cur_date": cur.isoformat(), "budget_level": LEVEL}}

    # Годовые итоги: сумма по субъектам (свод 95 есть не за все годы)
    out["annual"] = {
        str(y): [r3(i), r3(e), r3(a)]
        for y, i, e, a in con.sql(f"""
            SELECT period_year, sum(inc), sum(exp), sum(exp_a) FROM tot
            WHERE territory_code <> '95' AND period_months = 12 AND period_year >= {FIRST_YEAR}
            GROUP BY 1 ORDER BY 1""").fetchall()
    }

    # Расходы нарастающим итогом по датам: свод 95, а где его нет — сумма отчётов субъектов
    first_month = datetime.date(year - HEATMAP_YEARS + 1, 2, 1)
    monthly = {
        d.isoformat(): [r3(e), r3(a)]
        for d, e, a in con.sql(f"""
            SELECT report_date, sum(exp), sum(exp_a) FROM tot
            WHERE territory_code <> '95' AND report_date >= DATE '{first_month}' GROUP BY 1""").fetchall()
    }
    monthly.update({
        d.isoformat(): [r3(e), r3(a)]
        for d, e, a in con.sql(f"""
            SELECT report_date, exp, exp_a FROM tot
            WHERE territory_code = '95' AND report_date >= DATE '{first_month}'""").fetchall()
    })
    out["monthly"] = dict(sorted(monthly.items()))

    # Регионы за последний полный год; transfers — безвозмездные поступления от других бюджетов (2 02)
    out["regions"] = {
        code: {"name": name, "inc": r3(i), "exp": r3(e), "exp_a": r3(a), "transfers": r3(tr) or 0.0}
        for code, name, i, e, a, tr in con.sql(f"""
            SELECT t.territory_code, tr.name, t.inc, t.exp, t.exp_a, x.transfers
            FROM tot t
            JOIN territory tr USING (territory_code)
            LEFT JOIN (
                SELECT territory_code, max(executed_cons) / 1e9 AS transfers
                FROM v_0503317_income
                WHERE report_date = DATE '{d_year}' AND is_preferred AND kbk_code = '20200000000000000'
                GROUP BY 1
            ) x USING (territory_code)
            WHERE t.report_date = DATE '{d_year}' AND t.territory_code <> '95'
            ORDER BY 1""").fetchall()
    }

    # Свод: доходы по видам за последний полный год
    out["income"] = {
        kbk: r3(v)
        for kbk, v in con.sql(f"""
            SELECT kbk_code, max(executed_cons) / 1e9 FROM v_0503317_income
            WHERE report_date = DATE '{d_year}' AND is_preferred AND territory_code = '95' AND {INCOME_CODES}
            GROUP BY 1 ORDER BY 1""").fetchall()
        if v is not None
    }

    # Свод: расходы по разделам — исполнено и план на три даты (год, последний срез, срез годом ранее)
    expense: dict = {}
    for d, rz, e, a in con.sql(f"""
            SELECT report_date, rzpr_code, max(executed_cons) / 1e9, max(approved_cons) / 1e9
            FROM v_0503317_expense
            WHERE report_date IN ({date_list}) AND is_preferred AND territory_code = '95'
              AND rzpr_code LIKE '__00' AND csr_code = '0000000000' AND vr_code = '000'
            GROUP BY 1, 2 ORDER BY 1, 2""").fetchall():
        expense.setdefault(d.isoformat(), {})[rz] = [r3(e), r3(a)]
    out["expense"] = expense

    # Свод: расходы по уровням бюджета за последний полный год — [исполнено, план]
    levels: dict = {}
    for lvl, measure, v in con.sql(f"""
            SELECT v.budget_level, v.measure, max(v.value) / 1e9
            FROM v_value v
            WHERE v.form_code = '0503317' AND v.is_preferred AND v.territory_code = '95'
              AND v.report_date = DATE '{d_year}' AND v.section = 'expense'
              AND v.is_total_marker AND v.name ILIKE 'расходы%' AND v.rzpr_code IS NULL
              AND v.measure IN ('executed', 'approved')
            GROUP BY 1, 2""").fetchall():
        levels.setdefault(lvl, [None, None])[0 if measure == "executed" else 1] = r3(v)
    out["levels"] = dict(sorted(levels.items()))
    return out


def dump(data: dict, path: Path = OUT) -> None:
    """JSON с одной записью на строку — чтобы изменения читались в diff."""
    parts = []
    for key, val in data.items():
        if key == "meta" or not isinstance(val, dict):
            parts.append(f' {json.dumps(key)}: {json.dumps(val, ensure_ascii=False)}')
        else:
            rows = ",\n".join(f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in val.items())
            parts.append(f' {json.dumps(key)}: {{\n{rows}\n }}')
    path.write_text("{\n" + ",\n".join(parts) + "\n}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DB
    result = extract(db_path)
    dump(result)
    print(f"{OUT.relative_to(ROOT)}: год {result['meta']['year']}, срез на {result['meta']['cur_date']}, "
          f"{len(result['regions'])} территорий, {len(result['monthly'])} месячных срезов")

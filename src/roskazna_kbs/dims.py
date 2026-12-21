"""Справочники и классификация заголовков граф.

Заголовок графы-значения — это путь по шапке таблицы, например::

    «Утвержденные бюджетные назначения / бюджеты городских округов»
    «На конец отчетного периода / бюджет субъекта Российской Федерации»
    «Поступления / бюджеты муниципальных районов»

Из него извлекаются два измерения:

* ``measure`` — показатель (что измерено: утверждено, исполнено, остаток на
  начало/конец периода, поступления и т. п.);
* ``budget_level`` — уровень бюджета (бюджет субъекта, городские округа, ТГВФ,
  консолидированный бюджет, суммы, подлежащие исключению …).

Справочники ``BUDGET_LEVELS`` и ``MEASURES`` загружаются в БД как таблицы
``budget_level`` и ``measure``.
"""

from __future__ import annotations

import re

from .layout import norm_header

# (код, наименование, порядок, описание). Порядок — как в шапке формы 0503317.
BUDGET_LEVELS: list[tuple[str, str, int, str]] = [
    ("cons_subject_tgvf", "Консолидированный бюджет субъекта РФ и бюджет ТГВФ", 10,
     "Консолидированный бюджет субъекта РФ и бюджета территориального государственного внебюджетного фонда (итог формы)"),
    ("cons_subject_tgvf_elim", "Суммы, подлежащие исключению (консолидированный бюджет субъекта РФ и ТГВФ)", 11,
     "Взаимные расчёты между бюджетом субъекта/местными бюджетами и бюджетом ТГВФ, исключаемые при консолидации"),
    ("cons_subject", "Консолидированный бюджет субъекта РФ", 20,
     "Бюджет субъекта РФ и местные бюджеты на его территории (без ТГВФ)"),
    ("cons_subject_elim", "Суммы, подлежащие исключению (консолидированный бюджет субъекта РФ)", 21,
     "Межбюджетные трансферты между бюджетом субъекта и местными бюджетами, исключаемые при консолидации"),
    ("subject", "Бюджет субъекта РФ", 30, "Бюджет субъекта Российской Федерации"),
    ("local_total", "Местные бюджеты — всего", 40, "Итог по местным бюджетам (в старых макетах)"),
    ("local_elim", "Суммы, подлежащие исключению (местные бюджеты)", 41, "Исключаемые суммы внутри местных бюджетов (в старых макетах)"),
    ("intracity_mo", "Бюджеты внутригородских МО городов федерального значения", 50,
     "Бюджеты внутригородских муниципальных образований городов федерального значения (Москва, СПб, Севастополь)"),
    ("municipal_okrug", "Бюджеты муниципальных округов", 55, "Бюджеты муниципальных округов (с 2022 г. отдельной графой)"),
    ("municipal_city_okrug", "Бюджеты муниципальных и городских округов", 58,
     "Бюджеты муниципальных округов и городских округов одной графой (макеты 2020–2021 гг.)"),
    ("city_okrug", "Бюджеты городских округов", 60, "Бюджеты городских округов"),
    ("city_okrug_intracity", "Бюджеты городских округов и внутригородских МО гг. Москвы и С.-Петербурга", 62,
     "Одна графа для городских округов и внутригородских МО городов федерального значения (2006–2007 гг.)"),
    ("city_okrug_div", "Бюджеты городских округов с внутригородским делением", 65,
     "Бюджеты городских округов с внутригородским делением (с 2014 г.)"),
    ("intracity_district", "Бюджеты внутригородских районов", 70, "Бюджеты внутригородских районов (с 2014 г.)"),
    ("municipal_district", "Бюджеты муниципальных районов", 80, "Бюджеты муниципальных районов"),
    ("municipal_formations", "Бюджеты муниципальных образований", 82,
     "Так названа графа в HTML-версии ф. 0503323 до 2011 г.; по месту в макете соответствует муниципальным районам"),
    ("settlement", "Бюджеты городских и сельских поселений", 85, "Бюджеты городских и сельских поселений одной графой (макеты до 2016 г.)"),
    ("urban_settlement", "Бюджеты городских поселений", 90, "Бюджеты городских поселений"),
    ("rural_settlement", "Бюджеты сельских поселений", 95, "Бюджеты сельских поселений"),
    ("tgvf", "Бюджет ТГВФ", 100, "Бюджет территориального государственного внебюджетного фонда (ТФОМС)"),
    ("total", "Итого", 200, "Графа «ИТОГО» таблиц консолидируемых расчётов и справочных таблиц"),
    ("none", "Без уровня бюджета", 900, "Графа не относится к уровню бюджета (например, номер счёта)"),
]

# Порядок проверки важен: более специфичные шаблоны — раньше.
_LEVEL_RULES: list[tuple[str, re.Pattern]] = [
    ("cons_subject_tgvf_elim", re.compile(r"исключени.*консолидир.*субъект.*(внебюджет|фонд|ТГВФ|ГВБФ)", re.I)),
    ("cons_subject_elim", re.compile(r"исключени.*консолидир.*субъект", re.I)),
    ("local_elim", re.compile(r"исключени.*местн", re.I)),
    ("cons_subject_tgvf", re.compile(r"консолидир.*субъект.*(внебюджет|фонд|ГВБФ)", re.I)),
    ("cons_subject", re.compile(r"консолидир.*субъект", re.I)),
    # «Кассовые расходы бюджетных средств всего» (месячные HTML 2000–2003 гг.)
    ("cons_subject", re.compile(r"бюджетных\s+средств\s+всего|^\s*консолидированн\w*\s+бюджет\s*$", re.I)),
    # «бюджеты городских округов, внутригородских муниципальных образований г.Москвы и С.-Петербурга» (2006–2007 гг.)
    ("city_okrug_intracity", re.compile(r"городск\w*\s+округ\w*\s*,\s*внутригородск", re.I)),
    # «Консолидированный бюджет РФ и территориального внебюджетного фонда» (HTML ф. 0503323 до 2011 г.)
    ("cons_subject_tgvf", re.compile(r"консолидир\w*\s+бюджет\w*\s+РФ\s+и\s+территориальн", re.I)),
    # сокращения в «шахматках» до 2013 г.: «КБ субъекта РФ и тер. гос. ВБФ», «КБ субъекта РФ»
    ("cons_subject_tgvf", re.compile(r"^\s*КБ\s+субъект.*(ВБФ|фонд)", re.I)),
    ("cons_subject", re.compile(r"^\s*КБ\s+субъект", re.I)),
    ("intracity_mo", re.compile(r"внутригородск\w*\s+мун|городов\s+федерального\s+значения", re.I)),
    ("municipal_city_okrug", re.compile(r"муниципальн\w*\s+округ\w*\s*(,|и)\s*городск\w*\s+округ", re.I)),
    ("municipal_okrug", re.compile(r"муниципальн\w*\s+округ", re.I)),
    ("city_okrug_div", re.compile(r"городск\w*\s+округ\w*\s+с\s+внутригородск", re.I)),
    ("intracity_district", re.compile(r"внутригородск\w*\s+район", re.I)),
    ("city_okrug", re.compile(r"городск\w*\s+округ", re.I)),
    ("municipal_district", re.compile(r"муниципальн\w*\s+район", re.I)),
    ("settlement", re.compile(r"городск\w*\s+и\s+сельск\w*\s+поселени", re.I)),
    ("urban_settlement", re.compile(r"городск\w*\s+поселени", re.I)),
    ("rural_settlement", re.compile(r"сельск\w*\s+поселени", re.I)),
    ("settlement", re.compile(r"поселени", re.I)),
    ("tgvf", re.compile(r"внебюджетн\w*\s+фонд|ТГВФ|ТФОМС|ГВБФ|гос\.?\s+ВБФ|фонд\w*\s+обязательного\s+медицинского", re.I)),
    ("subject", re.compile(r"бюджет\w*\s+субъект|^\s*субъект\w*(\s+РФ|\s+Российской)?|(исполнение|на\s+год)\s+субъект", re.I)),
    ("local_total", re.compile(r"местн\w*\s+бюджет", re.I)),
    ("municipal_formations", re.compile(r"муниципальн\w*\s+образовани", re.I)),
    ("total", re.compile(r"^\s*(итого|всего)\s*$", re.I)),
]

# (код, наименование, описание)
MEASURES: list[tuple[str, str, str]] = [
    ("approved", "Утвержденные бюджетные назначения", "Годовые назначения по закону (решению) о бюджете с изменениями"),
    ("executed", "Исполнено", "Кассовое исполнение нарастающим итогом с начала года"),
    ("unexecuted", "Неисполненные назначения", "Утверждено минус исполнено (HTML-отчёты по приносящей доход деятельности 2008 г.)"),
    ("begin_balance", "На начало года", "Остаток (сумма) на начало отчётного года"),
    ("end_balance", "На конец отчетного периода", "Остаток (сумма) на конец отчётного периода"),
    ("inflow", "Поступления", "Поступления (таблица консолидируемых расчётов, ф. 0503317 разд. 4)"),
    ("obligations", "Обязательства", "Обязательства (справочная таблица ф. 0503320)"),
    ("income_change", "Доходы (изменение расчетов)", "Ф. 0503321, лист 2"),
    ("expense_change", "Расходы (изменение расчетов)", "Ф. 0503321, лист 2"),
    ("amount", "Сумма", "Значение без явного указания показателя в шапке (ф. 0503321, 0503323 и др.)"),
    ("other", "Прочее", "Заголовок графы не распознан — см. layout_column.header"),
]

_MEASURE_RULES: list[tuple[str, re.Pattern]] = [
    # «Неисполненные назначения» — раньше «назначени» (утверждено) и «исполнен»
    ("unexecuted", re.compile(r"неисполн", re.I)),
    ("approved", re.compile(r"утвержд|назначени|ассигнован", re.I)),
    ("executed", re.compile(r"исполнен|кассов", re.I)),
    # «… на н.г.» — на начало года (HTML ф. 0503320 за 2005 г.)
    ("begin_balance", re.compile(r"на\s+начало|на\s+н\.\s*г\.?(?!\w)", re.I)),
    ("end_balance", re.compile(r"на\s+конец", re.I)),
    ("inflow", re.compile(r"поступлени", re.I)),
    ("obligations", re.compile(r"обязательств", re.I)),
    ("income_change", re.compile(r"^доходы", re.I)),
    ("expense_change", re.compile(r"^расходы", re.I)),
]


def _norm(text: str) -> str:
    return norm_header(text)


def classify_level(header: str) -> str:
    """Уровень бюджета по самой нижней части заголовка графы, где он назван.

    «ИТОГО» — уровень ``total`` только если в заголовке нет другого уровня
    (в балансе 2012 г. «консолидированный бюджет / итого» — итог по видам деятельности).
    """
    parts = [_norm(p) for p in header.split(" / ") if p.strip()]
    for part in reversed(parts):
        for code, rx in _LEVEL_RULES:
            if code != "total" and rx.search(part):
                return code
    if any(_TOTAL_RE.search(p) for p in parts):
        return "total"
    return "none"


_TOTAL_RE = re.compile(r"^\s*(итого|всего)\s*$", re.I)

# Вид деятельности — третье измерение граф в балансе ф. 0503320 до 2013 г.
ACTIVITIES: list[tuple[str, str]] = [
    ("total", "Итого по видам деятельности"),
    ("budget", "Бюджетная деятельность"),
    ("income_generating", "Приносящая доход деятельность"),
]


# Вид деятельности в скобках (HTML ф. 0503320, 0503321 за 2005 г.): «Бюджет субъекта РФ (внебюджет)»,
# «… (бюджетная деятельность)», «… (внебюджетная деятельность)». Внебюджетная деятельность —
# прежнее название приносящей доход деятельности.
_PAREN_EXTRA_RE = re.compile(r"\(\s*внебюджет\w*(\s+деятельн\w*)?\s*\)", re.I)
_PAREN_BUDGET_RE = re.compile(r"\(\s*бю?джетн\w*\s+деятельн\w*\s*\)", re.I)


def classify_activity(header: str) -> str | None:
    parts = [_norm(p).casefold() for p in header.split(" / ") if p.strip()]
    if any(p.startswith("приносящ") for p in parts):
        return "income_generating"
    if any(re.match(r"^бю?джетн\w*(\s+деятельн\w*)?$", p) for p in parts):
        return "budget"
    if _PAREN_EXTRA_RE.search(header):
        return "income_generating"
    if _PAREN_BUDGET_RE.search(header):
        return "budget"
    if len(parts) > 1 and _TOTAL_RE.search(parts[-1]) and classify_level(header) != "total":
        return "total"
    return None


def classify_measure(header: str) -> str | None:
    """Показатель по верхним частям заголовка; None — если не указан."""
    parts = [_norm(p) for p in header.split(" / ") if p.strip()]
    for part in parts:
        for code, rx in _MEASURE_RULES:
            if rx.search(part):
                return code
    return None


def classify_columns(columns) -> dict[int, tuple[str, str, str | None]]:
    """{колонка Excel: (measure, budget_level, activity)} для граф-значений макета.

    Если у графы нет показателя в шапке (объединение группы не дотянуто до
    последней графы блока), берётся показатель, общий для остальных граф блока.
    """
    out: dict[int, tuple[str, str]] = {}
    by_block: dict[int, list] = {}
    for c in columns:
        if c.role == "value":
            by_block.setdefault(c.block, []).append(c)
    for cols in by_block.values():
        headers = {c.col: fix_header(c.header) for c in cols}
        measures = {c.col: classify_measure(headers[c.col]) for c in cols}
        known = {m for m in measures.values() if m}
        default = known.pop() if len(known) == 1 else None
        # «(внебюджет)» — вид деятельности, а не «внебюджетный фонд»: для уровня бюджета не учитывается
        levels = {c.col: classify_level(_PAREN_BUDGET_RE.sub("", _PAREN_EXTRA_RE.sub("", headers[c.col]))) for c in cols}
        # Уровни, у которых есть графа «(внебюджет)»: их графы без пометки — бюджетная деятельность,
        # графы остальных уровней (консолидированный бюджет) — итог по видам деятельности.
        extra_levels = {levels[c.col] for c in cols if _PAREN_EXTRA_RE.search(headers[c.col])}
        ordered = sorted(cols, key=lambda c: c.col)
        for k, c in enumerate(ordered):
            h = headers[c.col]
            level = levels[c.col]
            m = measures[c.col]
            if m is None and default is None and known and level != "none":
                # Две группы граф («на н.г.» | «на конец периода»), а у первой графы группы показатель
                # не назван: «Консолидированный бюджет … и бюджеты ТГВФ» (HTML ф. 0503320 за 2005 г.) —
                # показатель ближайшей графы справа в блоке.
                m = next((measures[x.col] for x in ordered[k + 1:] if measures[x.col]), None)
            if m is None:
                m = default if (default and level != "none") else "amount"
            activity = classify_activity(h)
            if activity is None and extra_levels and level != "none":
                activity = "budget" if level in extra_levels else "total"
            out[c.col] = (m, level, activity)
    return out


# Опечатки в шапках источника, из-за которых графа получает чужой уровень бюджета.
# Ф. 0503323 за 2012–2013 гг.: графы 8–10 (консолидированный бюджет субъекта, между графами
# сумм, подлежащих исключению) подписаны «Бюджет субъекта Росссисйкой Федерации» — с опечаткой,
# по которой их и отличаем от настоящих граф бюджета субъекта (12–13).
HEADER_FIXES: list[tuple[re.Pattern, str]] = [
    (re.compile(r"^Бюджет субъекта Росссисйкой Федерации", re.I), "Консолидированный бюджет субъекта Российской Федерации"),
]


def fix_header(header: str) -> str:
    for rx, repl in HEADER_FIXES:
        header = rx.sub(repl, header)
    return header

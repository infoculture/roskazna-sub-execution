"""Постер 6. Дефицит по регионам: баланс каждого субъекта РФ за каждый год с 2000 г., тёмная тема.

Строка — субъект (или федеральный округ), столбец — год, цвет — баланс в процентах к доходам
в тех же классах, что на плиточной карте (regions.py). Высота постера зависит от числа строк.
"""

from __future__ import annotations

from common import *
from regions import BINS, bin_color

TITLE = "Дефицит: каждый регион"

OKRUGS = ["Центральный", "Северо-Западный", "Южный", "Северо-Кавказский", "Приволжский", "Уральский", "Сибирский",
          "Дальневосточный"]
RP, CH = 25, 23  # шаг строк и высота ячейки
TOP = 396  # начало таблицы


def _rows() -> list[tuple[str, list[str]]]:
    """Округа и коды субъектов внутри них: сначала те, у кого дефицит бывает чаще."""
    out = []
    for ok in OKRUGS:
        codes = [c for c, r in BALANCE_REGIONS.items() if r["okrug"].startswith(ok)]
        codes.sort(key=lambda c: (-DEFICIT_YEARS[c][0] / DEFICIT_YEARS[c][1], short_name(c)))
        out.append((ok, codes))
    assert sum(len(c) for _, c in out) == len(BALANCE_REGIONS), "субъект без федерального округа"
    return out


_BODY = 100 + 2 * 30 + sum(16 + 28 + RP * len(c) for _, c in _rows())
HEIGHT = TOP + _BODY + 34 + 150


def build() -> str:
    th = DARK
    ink, ink2, bg, grid = th["ink"], th["ink2"], th["bg"], th["grid"]
    years = sorted(BALANCE)
    ytd = D["regions_ytd"] if HAS_CUR else {}
    NW = 196  # колонка названий
    XN = CW - 112  # колонка «лет с дефицитом»
    XC = XN - 14 - 36  # колонка текущего года
    PX = ((XC - 12 if ytd else XN - 14) - NW) / len(years)
    o = []

    def cell(x, y, v, bold=False):
        fill = bin_color(v)
        r = round(v)
        return (rect(x, y, PX - 2, CH, fill, rx=4) +
                T(x + (PX - 2) / 2, y + CH / 2 + 4.3, num(r, 0, True) if r else "0", 12, 700 if bold else 500,
                  text_on(fill), "middle"))

    def row(y, name, series, cur, bold=False, tail=None):
        """series: {год: [доходы, баланс]}; cur: [доходы, расходы] с начала текущего года."""
        s = [T(0, y + CH / 2 + 5, name, 14.5, 700 if bold else 500, ink)]
        for i, yr in enumerate(years):
            x = NW + i * PX
            if yr in series:
                s.append(cell(x, y, series[yr][1] / series[yr][0] * 100, bold))
            else:  # субъекта ещё не было в отчётности
                s.append(line(x + PX / 2 - 5, y + CH / 2, x + PX / 2 + 3, y + CH / 2, th["axis"], 2))
        if cur:
            s.append(cell(XC, y, (cur[0] - cur[1]) / cur[0] * 100, bold))
        if tail:
            k, total = tail
            s.append(rect(XN, y + CH / 2 - 5, 48, 10, ORANGE_TRACK_DARK, rx=5))
            if k:
                s.append(rect(XN, y + CH / 2 - 5, max(10, 48 * k / total), 10, th["orange"], rx=5))
            s.append(T(CW, y + CH / 2 + 5, f"{k} из {total}", 13, 600, ink, "end"))
        return "".join(s)

    def year_labels(y):
        s = [T(NW + i * PX + (PX - 2) / 2, y, f"{yr % 100:02d}" if yr % 5 else str(yr), 12.5, 600, ink2, "middle")
             for i, yr in enumerate(years)]
        if ytd:
            s.append(T(XC + (PX - 2) / 2, y, f"{CUR_YEAR}*", 12.5, 600, ink2, "middle"))
        return "".join(s)

    # легенда
    sw = 62
    o.append(T(0, 14, "Баланс за год, % доходов: «−» дефицит, «+» профицит, 0 — меньше половины процента", 14, 500, ink2))
    for i, (_, hi, key) in enumerate(BINS):
        o.append(rect(i * sw, 26, sw - 2, 14, DIV_DARK[key], rx=3))
        if i < len(BINS) - 1:
            o.append(T((i + 1) * sw - 1, 58, num(hi, 0, True), 13, 500, ink2, "middle"))
    o.append(T(CW, 14, "Внутри округа регионы идут от частого дефицита к редкому", 14, 500, ink2, "end"))
    o.append(year_labels(90))
    o.append(T(CW, 90, "лет с дефицитом", 12.5, 600, ink2, "end"))

    # итоговые строки
    y = 100
    all_ytd = [sum(v[i] for v in ytd.values()) for i in range(2)] if ytd else None
    o.append(row(y, "Все регионы", BALANCE, all_ytd, True, (sum(1 for v in BALANCE.values() if v[1] < 0), len(BALANCE))))
    y += 30
    o.append(T(0, y + 16, "Регионов с дефицитом", 14.5, 500, ink2))
    for i, yr in enumerate(years):
        k = sum(1 for r in BALANCE_REGIONS.values() if yr in r["years"] and r["years"][yr][1] < 0)
        o.append(T(NW + i * PX + (PX - 2) / 2, y + 16, str(k), 13, 600, ink, "middle"))
    if ytd:
        k = sum(1 for c in BALANCE_REGIONS if c in ytd and ytd[c][0] < ytd[c][1])
        o.append(T(XC + (PX - 2) / 2, y + 16, str(k), 13, 600, ink, "middle"))
    y += 30

    for ok, codes in _rows():
        y += 16
        o.append(line(0, y - 7, CW, y - 7, grid, 1))
        total: dict = {}
        for c in codes:
            for yr, (i, b) in BALANCE_REGIONS[c]["years"].items():
                t = total.setdefault(yr, [0.0, 0.0])
                t[0], t[1] = t[0] + i, t[1] + b
        cur = [sum(ytd[c][i] for c in codes if c in ytd) for i in range(2)] if ytd else None
        o.append(row(y, f"{ok} ФО", total, cur, True, (sum(1 for v in total.values() if v[1] < 0), len(total))))
        y += 28
        for c in codes:
            o.append(row(y, short_name(c), BALANCE_REGIONS[c]["years"], ytd.get(c), False, DEFICIT_YEARS[c]))
            y += RP
    o.append(year_labels(y + 16))
    table = svg(TOP, y + 24, "".join(o),
                f"Таблица: баланс консолидированного бюджета каждого субъекта РФ за {years[0]}–{years[-1]} годы, % доходов")

    # вывод подзаголовка — по регионам с полным рядом
    full = {c: k for c, (k, total) in DEFICIT_YEARS.items() if total == len(years)}

    def leaders(best):
        k = best(full.values())
        names = [REGIONS[c]["name"] for c, v in full.items() if v == k]
        return (names[0] if len(names) == 1 else f"{len(names)} {plural(len(names), 'регион', 'региона', 'регионов')}"), k

    (a, ka), (b, kb) = leaders(max), leaders(min)
    deck = (f"Баланс консолидированного бюджета каждого субъекта РФ за {years[0]}–{years[-1]} годы. Чаще всех с дефицитом — "
            f"{a}: {ka} {plural(ka, 'год', 'года', 'лет')} из {len(years)}, реже всех — {b}: {kb}.")
    foot = (f"За {years[0]}–2004 годы — ф.{NBSP}0524100. Объединённые регионы — в нынешних границах; прочерк — регион ещё не отчитывался; "
            "состав округов — по последней отчётности; г. Байконур и ФТ «Сириус» входят только в строку «Все регионы».")
    if ytd:
        foot += (f" * {CUR_YEAR} — за {months_ru(CUR_MONTHS)}; с годами не сравнивайте: к концу года баланс обычно ухудшается.")
    return poster(th, f"Дефицит по регионам · {years[0]}–{CUR_YEAR} годы",
                  ["Каждый регион, каждый год:", "кто жил с дефицитом"], deck, table, foot, height=HEIGHT)

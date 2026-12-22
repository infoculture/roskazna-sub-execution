"""Постер 2. Регионы: баланс бюджета на плиточной карте, два рейтинга и диаграмма рассеяния, тёмная тема.

Плитка — субъект РФ, цвет — профицит или дефицит консолидированного бюджета в процентах к доходам
за последний полный год. Раскладка плиток составлена вручную, география приблизительная.
"""

from __future__ import annotations

import statistics

from common import *

TITLE = "Карта регионов"

# код территории Казначейства → (колонка, строка, подпись плитки)
GRID = {
    "49": (3, 0, "МУРМ"), "84": (7, 0, "НАО"), "90": (10, 0, "ЯНАО"), "88": (18, 0, "ЧУК"),
    "72": (1, 1, "СПБ"), "45": (2, 1, "ЛЕН"), "06": (3, 1, "КАР"), "30": (4, 1, "ВОЛОГ"), "24": (5, 1, "АРХ"),
    "07": (6, 1, "КОМИ"), "87": (10, 1, "ХМАО"), "65": (12, 1, "ТОМ"), "19": (13, 1, "КЯР"), "16": (15, 1, "ЯКУ"),
    "47": (17, 1, "МАГ"), "38": (18, 1, "КАМЧ"),
    "57": (1, 2, "ПСК"), "50": (2, 2, "НОВГ"), "36": (3, 2, "ТВЕР"), "71": (4, 2, "ЯРОС"), "41": (5, 2, "КОСТ"),
    "40": (6, 2, "КИР"), "13": (7, 2, "УДМ"), "56": (8, 2, "ПЕРМ"), "62": (9, 2, "СВЕР"), "67": (10, 2, "ТЮМ"),
    "52": (11, 2, "ОМСК"), "51": (12, 2, "НСК"), "39": (13, 2, "КЕМ"), "34": (14, 2, "ИРК"), "91": (15, 2, "ЗАБ"),
    "23": (16, 2, "АМУР"), "22": (17, 2, "ХАБ"), "61": (18, 2, "САХ"),
    "35": (0, 3, "КЛНГ"), "63": (1, 3, "СМОЛ"), "48": (2, 3, "МО"), "73": (3, 3, "МСК"), "28": (4, 3, "ВЛАД"),
    "33": (5, 3, "ИВАН"), "32": (6, 3, "НИЖ"), "08": (7, 3, "МАР"), "11": (8, 3, "ТАТ"), "01": (9, 3, "БАШ"),
    "69": (10, 3, "ЧЕЛ"), "43": (11, 3, "КУРГ"), "17": (12, 3, "АЛТ"), "80": (13, 3, "ХАК"), "02": (14, 3, "БУР"),
    "78": (16, 3, "ЕАО"), "20": (17, 3, "ПРИМ"),
    "27": (1, 4, "БРЯН"), "37": (2, 4, "КАЛУЖ"), "66": (3, 4, "ТУЛ"), "59": (4, 4, "РЯЗ"), "09": (5, 4, "МОРД"),
    "15": (6, 4, "ЧУВ"), "68": (7, 4, "УЛЬЯ"), "42": (8, 4, "САМ"), "53": (9, 4, "ОРЕН"), "77": (12, 4, "Р.АЛТ"),
    "12": (13, 4, "ТЫВА"),
    "54": (2, 5, "ОРЛ"), "46": (3, 5, "ЛИП"), "64": (4, 5, "ТАМБ"), "55": (5, 5, "ПЕНЗ"), "60": (6, 5, "САР"),
    "44": (2, 6, "КУРС"), "26": (3, 6, "БЕЛГ"), "31": (4, 6, "ВОР"), "29": (5, 6, "ВОЛГ"),
    "70": (1, 7, "ЗАП"), "82": (2, 7, "ДНР"), "83": (3, 7, "ЛНР"), "58": (4, 7, "РОСТ"), "05": (5, 7, "КАЛМ"),
    "25": (6, 7, "АСТР"),
    "97": (1, 8, "ХЕРС"), "75": (2, 8, "КРЫМ"), "18": (3, 8, "КДР"), "21": (4, 8, "СТАВ"), "14": (5, 8, "ИНГ"),
    "94": (6, 8, "ЧЕЧ"), "03": (7, 8, "ДАГ"),
    "74": (2, 9, "СЕВ"), "76": (3, 9, "АДЫГ"), "79": (4, 9, "КЧР"), "04": (5, 9, "КБР"), "10": (6, 9, "РСО"),
}
assert len({(c, r) for c, r, _ in GRID.values()}) == len(GRID), "две плитки в одной ячейке"

# границы классов баланса, % к доходам → ключ цвета в DIV_DARK
BINS = [(-1e9, -15, "o4"), (-15, -10, "o3"), (-10, -5, "o2"), (-5, -1, "o1"), (-1, 1, "n"), (1, 5, "b1"), (5, 1e9, "b2")]

# Подписи точек на диаграмме рассеяния: код → (сдвиг x, сдвиг y, выравнивание). Подобраны вручную под
# данные 2025 г.; при обновлении данных проверьте, что подписи не наезжают друг на друга.
SCATTER_LABELS = {
    "30": (11, 5, "start"), "67": (-11, 5, "end"), "90": (11, 5, "start"), "39": (11, 5, "start"),
    "61": (-11, 5, "end"), "24": (11, 5, "start"), "73": (-11, 5, "end"), "70": (11, 5, "start"),
    "14": (11, 5, "start"), "94": (-11, -6, "end"), "12": (-11, 12, "end"), "97": (11, 14, "start"),
    "44": (-11, 5, "end"), "63": (11, 0, "start"),
}


def bin_color(v: float) -> str:
    return next((DIV_DARK[key] for lo, hi, key in BINS if lo <= v < hi), DIV_DARK["n"])


def build() -> str:
    th = DARK
    ink, ink2, bg, grid, axis = th["ink"], th["ink2"], th["bg"], th["grid"], th["axis"]
    missing = sorted(set(GRID) - set(REGIONS))
    assert not missing, f"нет данных за {YEAR} год по территориям {missing}"
    rows = []
    for code in GRID:
        r = REGIONS[code]
        bal = r["inc"] - r["exp"]
        rows.append(dict(code=code, bal=bal, pct=bal / r["inc"] * 100, tr=r["transfers"] / r["inc"] * 100))
    n_def = sum(1 for r in rows if r["bal"] < 0)
    sum_def = -sum(r["bal"] for r in rows if r["bal"] < 0)
    sum_sur = sum(r["bal"] for r in rows if r["bal"] > 0)

    # ---- плиточная карта
    P = 68
    out = []
    for r in rows:
        c, rw, ab = GRID[r["code"]]
        x, y = 2 + c * P, rw * P
        fill = bin_color(r["pct"])
        tc = text_on(fill)
        out.append(rect(x, y, P - 4, P - 4, fill, rx=7))
        out.append(T(x + 7, y + 20, ab, 13, 700, tc, ls="0.02em"))
        v = round(r["pct"])
        out.append(T(x + 7, y + 53, num(v, 0, True) if v else "0", 19, 600, tc))
    lx, sw = 752, 62  # легенда — в свободном месте над Сибирью
    out.append(T(lx, 14, f"Баланс за {YEAR} год, % к доходам: «−» дефицит, «+» профицит", 14, 500, ink2))
    for i, (lo, hi, key) in enumerate(BINS):
        out.append(rect(lx + i * sw, 26, sw - 2, 14, DIV_DARK[key], rx=3))
        if i < len(BINS) - 1:
            out.append(T(lx + (i + 1) * sw - 1, 58, num(hi, 0, True), 13, 500, ink2, "middle"))

    # ---- два рейтинга в свободном углу карты
    def rank(x, y, title, sub, items, fmt, vmax):
        o = [T(x, y + 16, title, 17, 700, ink), T(x, y + 37, sub, 13.5, 400, ink2)]
        for i, (name, v) in enumerate(items):
            yy = y + 58 + i * 30
            bw = v / vmax * 100
            o.append(T(x, yy + 15, name, 14.5, 500, ink))
            o.append(hbar(x + 166, yy + 3, bw, 14, th["orange"]))
            o.append(T(x + 166 + bw + 8, yy + 15, fmt(v), 14.5, 600, ink))
        return "".join(o)

    deep = [r for r in sorted(rows, key=lambda r: r["pct"])[:8] if r["bal"] < 0]
    big = [r for r in sorted(rows, key=lambda r: r["bal"])[:8] if r["bal"] < 0]
    if deep:
        out.append(rank(596, 368, "Самые глубокие дефициты", "% к доходам бюджета",
                        [(short_name(r["code"]), -r["pct"]) for r in deep], lambda v: MINUS + num(v, 1), -deep[0]["pct"]))
        out.append(rank(960, 368, "Самые крупные дефициты", "млрд ₽",
                        [(short_name(r["code"]), -r["bal"]) for r in big], lambda v: MINUS + num(v, 0), -big[0]["bal"]))
    map_svg = svg(420, 680, "".join(out),
                  f"Плиточная карта: баланс консолидированных бюджетов субъектов РФ за {YEAR} год, % к доходам")

    # ---- диаграмма рассеяния: зависимость от трансфертов и баланс
    s = []
    L_, R_, T_, B_ = 56, CW, 84, 452
    x_max = max(40, nice_ceil(max(r["tr"] for r in rows), 20))
    y_lo = min(-10, nice_floor(min(r["pct"] for r in rows), 10))
    y_hi = max(10, nice_ceil(max(r["pct"] for r in rows), 5))
    X = lambda v: L_ + v / x_max * (R_ - L_)
    Y = lambda v: T_ + (y_hi - v) / (y_hi - y_lo) * (B_ - T_)
    # Заголовок — вывод из данных: проверяем, что самые глубокие дефициты действительно у регионов
    # с малой долей трансфертов; иначе заголовок нейтральный.
    med_all = statistics.median(r["tr"] for r in rows)
    med_deep = statistics.median(r["tr"] for r in sorted(rows, key=lambda r: r["pct"])[:10])
    head = ("Глубже всех в минус ушли регионы, которые живут на свои доходы" if med_deep < 0.75 * med_all
            else "Баланс бюджета и зависимость региона от трансфертов")
    s.append(T(0, 22, head, 22, 700, ink))
    s.append(T(0, 50, "Каждая точка — регион. По горизонтали — доля трансфертов из других бюджетов в доходах, "
                      "по вертикали — баланс бюджета, % к доходам.", 15, 400, ink2))
    v = y_lo
    while v <= y_hi:
        s.append(line(L_, Y(v), R_, Y(v), axis if v == 0 else grid, 1))
        s.append(T(L_ - 10, Y(v) + 5, num(v, 0, True) if v else "0", 13, 500, ink2, "end"))
        v += 10
    for v in range(0, int(x_max) + 1, 20):
        s.append(T(X(v), B_ + 24, f"{v}%", 13, 500, ink2, "middle"))
        if v:
            s.append(line(X(v), T_, X(v), B_, grid, 1))
    s.append(T(R_, B_ + 46, "доля трансфертов в доходах →", 13, 500, ink2, "end"))
    s.append(T(X(0.65 * x_max), Y(0) - 9, "↑ профицит", 13, 500, ink2, "middle"))
    s.append(T(X(0.65 * x_max), Y(0) + 19, "↓ дефицит", 13, 500, ink2, "middle"))
    for r in sorted(rows, key=lambda r: -abs(r["pct"])):  # яркие точки — под спокойными
        s.append(circle(X(r["tr"]), Y(r["pct"]), 6.5, bin_color(r["pct"]), bg))
    by_code = {r["code"]: r for r in rows}
    for code, (dx, dy, anchor) in SCATTER_LABELS.items():
        r = by_code[code]
        s.append(T(X(r["tr"]) + dx, Y(r["pct"]) + dy, short_name(code), 13.5, 500, ink, anchor))
    sc_svg = svg(1150, 500, "".join(s),
                 f"Диаграмма рассеяния: доля трансфертов в доходах и баланс бюджета по регионам, {YEAR} год")

    n = len(rows)
    verb = "закончил" if plural(n_def, "1", "2", "5") == "1" else "закончили"
    deck = (f"Баланс консолидированного бюджета каждого субъекта РФ: профицит или дефицит в процентах к доходам. "
            f"Суммарный дефицит — {money(sum_def)} ₽, профицит остальных регионов — {money(sum_sur)} ₽.")
    ytd_rows = {c: D["regions_ytd"][c] for c in GRID if c in D["regions_ytd"]} if HAS_CUR else {}
    now = ""
    if ytd_rows:  # с начала текущего года против тех же месяцев прошлого
        gaps = [v[1] - v[0] for v in ytd_rows.values() if v[1] > v[0]]
        gaps_prev = [v[3] - v[2] for v in ytd_rows.values() if v[3] > v[2]]
        n_cur = len(gaps)
        n_prev = len(gaps_prev)
        now = (f"За {months_ru(CUR_MONTHS)} {CUR_YEAR} года в минусе {n_cur} "
               f"{plural(n_cur, 'регион', 'региона', 'регионов')}, суммарно на {money(sum(gaps))} ₽; годом ранее — "
               f"{n_prev} {plural(n_prev, 'регион', 'региона', 'регионов')} на {money(sum(gaps_prev))} ₽.")
    return poster(th, f"Регионы · {YEAR} год",
                  [f"{n_def} {plural(n_def, 'регион', 'региона', 'регионов')} из {n} {verb}", f"{YEAR} год с дефицитом"],
                  deck, map_svg + sc_svg,
                  "Состав территорий — по отчётности Казначейства; не показаны г. Байконур и федеральная территория «Сириус».", now)

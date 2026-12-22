"""Постер 5. Дефицит в целом: баланс бюджетов регионов с 2000 г., светлая тема.

Баланс по годам, сколько регионов закончили год с дефицитом, баланс внутри года нарастающим
итогом и регионы, у которых дефицит бывает чаще и реже всего.
"""

from __future__ import annotations

import math

from common import *

TITLE = "Дефицит: динамика в целом"


def count_groups(limit: int = 10) -> tuple[list, list]:
    """Регионы с полным рядом: чаще и реже всего с дефицитом, [(код, лет с дефицитом)].

    Список обрывается на границе значений, чтобы не отсекать часть регионов с одинаковым числом лет.
    """
    rows = [(c, n) for c, (n, total) in DEFICIT_YEARS.items() if total == len(BALANCE)]

    def cut(items):
        k = min(limit, len(items) - 1)
        while k > 0 and items[k - 1][1] == items[k][1]:
            k -= 1
        return items[:k or limit]

    often = sorted(rows, key=lambda r: (-r[1], short_name(r[0])))
    rare = sorted(rows, key=lambda r: (r[1], short_name(r[0])))
    return cut(often), cut(rare)


def build() -> str:
    th = LIGHT
    ink, ink2, bg, grid, axis = th["ink"], th["ink2"], th["bg"], th["grid"], th["axis"]
    years = sorted(BALANCE)
    pct = {y: b / i * 100 for y, (i, b) in BALANCE.items()}
    n_def = sum(1 for y in years if pct[y] < 0)
    n = len(years)

    # ---- баланс по годам
    L_ = 48
    band, bw = (CW - L_) / n, 24
    cx = lambda i: L_ + (i + 0.5) * band
    s = []
    T_, B_ = 78, 416
    top, bot = math.ceil(max(pct.values()) + 1), math.floor(min(pct.values()) - 1)
    Y = lambda v: T_ + (top - v) / (top - bot) * (B_ - T_)
    s.append(T(0, 22, "Баланс бюджетов регионов, % доходов", 22, 700, ink))
    s.append(T(0, 48, "Профицит — вверх, дефицит — вниз; под годами — сумма в млрд ₽", 15, 400, ink2))
    for v in range(-15, 16, 5):
        if bot <= v <= top:
            s.append(line(L_, Y(v), CW, Y(v), axis if v == 0 else grid, 1))
            s.append(T(L_ - 8, Y(v) + 4.5, num(v, 0, True) if v else "0", 13, 500, ink2, "end"))
    for i, y in enumerate(years):
        v, last = pct[y], y == years[-1]
        s.append(vbar(cx(i) - bw / 2, Y(0), Y(v), bw, th["blue"] if v >= 0 else th["orange"]))
        s.append(T(cx(i), Y(v) - 8 if v >= 0 else Y(v) + 18, num(v, 1, True), 13.5, 700 if last else 600, ink, "middle"))
        s.append(T(cx(i), B_ + 26, str(y), 13.5, 700 if last else 500, ink if last else ink2, "middle"))
        s.append(T(cx(i), B_ + 47, num(BALANCE[y][1], 0, True), 12.5, 700 if last else 500, ink if last else ink2, "middle"))
    s.append(T(0, B_ + 47, "млрд ₽", 12.5, 500, ink2))
    top1 = 418  # подзаголовок занимает три строки
    a_h = B_ + 56
    chart_a = svg(top1, a_h, "".join(s), f"Баланс консолидированных бюджетов субъектов РФ по годам, {years[0]}–{years[-1]}, % доходов")

    # ---- сколько регионов с дефицитом
    s = []
    T_, B_ = 72, 226
    counts = {y: [sum(1 for r in BALANCE_REGIONS.values() if y in r["years"] and r["years"][y][1] < 0),
                  sum(1 for r in BALANCE_REGIONS.values() if y in r["years"])] for y in years}
    n_max = max(c[1] for c in counts.values())
    Yc = lambda v: B_ - v / n_max * (B_ - T_)
    s.append(T(0, 22, "Сколько регионов закончили год с дефицитом", 22, 700, ink))
    light = mix([bg, th["blue"]], 0.38)
    s.append(rect(0, 37, 12, 12, th["orange"], rx=3))
    s.append(T(18, 48, "с дефицитом", 15, 400, ink2))
    s.append(rect(122, 37, 12, 12, light, rx=3))
    steps = []  # с какого года сколько регионов в ряду
    for y in years:
        if not steps or steps[-1][1] != counts[y][1]:
            steps.append((y, counts[y][1]))
    seg = [f"{steps[0][1]} — по {steps[1][0] - 1} год" if len(steps) > 1 else f"{steps[0][1]}"]
    seg += [f"{k} — с {y}-го" for y, k in steps[1:]]
    s.append(T(140, 48, f"без дефицита. Всего регионов в нынешних границах: {', '.join(seg)}", 15, 400, ink2))
    for i, y in enumerate(years):
        d, k = counts[y]
        last = y == years[-1]
        s.append(rect(cx(i) - 17, Yc(d), 34, B_ - Yc(d), th["orange"], rx=0))
        if k > d:
            s.append(vbar(cx(i) - 17, Yc(d) - 2, Yc(k), 34, light))
        s.append(T(cx(i), Yc(d) + 19, str(d), 14, 700, ink, "middle"))
        s.append(T(cx(i), B_ + 22, str(y), 13.5, 700 if last else 500, ink if last else ink2, "middle"))
    s.append(line(L_, B_, CW, B_, axis, 1))
    top2 = top1 + a_h + 36
    b_h = B_ + 30
    chart_b = svg(top2, b_h, "".join(s), "Число регионов, закончивших год с дефицитом, по годам")

    # ---- баланс внутри года
    s = []
    top3 = top2 + b_h + 36
    L2, R2, T_, B_ = 40, 590, 72, 338
    within = {int(y): [m / w["base"] * 100 for m in w["months"]] for y, w in D["balance_within"].items()}
    full = [y for y, v in within.items() if len(v) == 12]
    back = [y for y in full if y != YEAR]
    lo = [min(within[y][m] for y in back) for m in range(12)]
    hi = [max(within[y][m] for y in back) for m in range(12)]
    vals = lo + hi + within[YEAR] + (within[CUR_YEAR] if HAS_CUR else [])
    top_, bot_ = math.ceil(max(vals) + 0.5), math.floor(min(vals) - 0.5)
    X = lambda i: L2 + i / 12 * (R2 - L2)
    Y2 = lambda v: T_ + (top_ - v) / (top_ - bot_) * (B_ - T_)
    s.append(T(0, 22, "Баланс с начала года, % годовых доходов", 20, 700, ink))
    lx, items = 0.0, []
    if HAS_CUR:
        items.append((th["orange"], f"{CUR_YEAR}: ", f"{num(within[CUR_YEAR][-1], 1, True)}% за {CUR_MONTHS} мес.*"))
    items.append((ink2, f"{YEAR}: ", f"{num(within[YEAR][11], 1, True)}% за год"))
    for color, strong, text in items:
        s.append(circle(lx + 6, 41, 5.5, color, bg))
        s.append(T2(lx + 18, 46, [(strong, 14, 700, ink), (text, 14, 400, ink2)]))
        lx += 18 + (len(strong) + len(text)) * 7.9 + 18
    s.append(f'<rect x="{lx:.1f}" y="35" width="18" height="12" rx="3" fill="{th["gray"]}" fill-opacity="0.32"></rect>')
    s.append(T(lx + 26, 46, f"разброс за {min(back)}–{max(back)}", 14, 400, ink2))
    for v in range(-20, 21, 5):
        if bot_ <= v <= top_:
            s.append(line(L2, Y2(v), R2, Y2(v), axis if v == 0 else grid, 1))
            s.append(T(L2 - 8, Y2(v) + 4.5, num(v, 0, True) if v else "0", 12.5, 500, ink2, "end"))
    for i, name in enumerate(MONTHS, 1):
        s.append(T(X(i), B_ + 20, name, 12.5, 500, ink2, "middle"))
    pts = [(X(0), Y2(0))] + [(X(m + 1), Y2(hi[m])) for m in range(12)] + [(X(m + 1), Y2(lo[m])) for m in reversed(range(12))]
    s.append('<path d="M' + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts) + f' Z" fill="{th["gray"]}" fill-opacity="0.32"></path>')
    s.append(polyline([(X(0), Y2(0))] + [(X(m + 1), Y2(v)) for m, v in enumerate(within[YEAR])], ink2, 2))
    s.append(circle(X(12), Y2(within[YEAR][11]), 5, ink2, bg))
    if HAS_CUR:
        p = [(X(0), Y2(0))] + [(X(m + 1), Y2(v)) for m, v in enumerate(within[CUR_YEAR])]
        s.append(polyline(p, th["orange"], 3))
        s.append(circle(*p[-1], 6, th["orange"], bg))
        # чем заканчивались годы, где к этой дате баланс был не лучше нынешнего
        now = within[CUR_YEAR][-1]
        worse = [y for y in full if within[y][CUR_MONTHS - 1] <= now]
        ends = [within[y][11] for y in worse]
        if worse and max(ends) < 0:
            names = " и ".join(filter(None, [", ".join(map(str, worse[:-1])), str(worse[-1])]))
            depth = [num(-v, 1) for v in (max(ends), min(ends))]
            span = f"{depth[0]}–{depth[1]}%" if depth[0] != depth[1] else f"{depth[0]}%"
            s.append(T(0, B_ + 48, f"Ниже, чем сейчас, баланс на {date_ru(CUR)} был в {names} "
                                   f"{plural(len(worse), 'году', 'годах', 'годах')}:", 14, 500, ink))
            s.append(T(0, B_ + 67, f"{'он закончился' if len(worse) == 1 else 'все они закончились'} дефицитом {span} доходов.",
                       14, 500, ink))
    chart_c = svg(top3, B_ + 72, "".join(s), "Баланс бюджетов регионов нарастающим итогом внутри года, % годовых доходов", width=620)

    # ---- кто чаще и реже всего
    often, rare = count_groups()
    s = [T(0, 22, f"Лет с дефицитом из {n}: чаще и реже всего", 20, 700, ink)]
    for x, title, items in ((0, "Чаще всего", often), (302, "Реже всего", rare)):
        s.append(T(x, 50, title, 14, 600, ink2))
        for i, (code, k) in enumerate(items):
            y = 64 + i * 28.5
            s.append(T(x, y + 15, short_name(code), 14.5, 500, ink))
            w = k / n * 92
            s.append(hbar(x + 158, y + 3, w, 14, th["orange"]))
            s.append(T(x + 158 + w + 7, y + 15, str(k), 14.5, 600, ink))
    chart_d = svg(top3, B_ + 72, "".join(s), "Регионы, у которых дефицит бывает чаще и реже всего", left=M + 706, width=590)

    deepest = min(years, key=lambda y: pct[y])
    largest = min(years, key=lambda y: BALANCE[y][1])
    if deepest == largest:
        extreme = f"Самый большой дефицит — в {deepest} году: {num(-pct[deepest], 1)}% доходов, {money(-BALANCE[deepest][1])} ₽."
    else:
        extreme = (f"Самый глубокий дефицит — в {deepest} году ({num(-pct[deepest], 1)}% доходов), самый большой в рублях — "
                   f"в {largest}-м ({money(-BALANCE[largest][1])} ₽, {num(-pct[largest], 1)}% доходов).")
    foot = f"За {years[0]}–2004 годы — ф.{NBSP}0524100; объединённые регионы — в нынешних границах."
    if HAS_CUR:
        foot += f" * {CUR_YEAR} год — к годовому плану доходов."
    return poster(th, f"Дефицит в целом · {years[0]}–{CUR_YEAR} годы",
                  [f"{n_def} {plural(n_def, 'год', 'года', 'лет')} из {n} регионы", "закончили с дефицитом"],
                  f"Доходы минус расходы консолидированных бюджетов всех субъектов РФ за {years[0]}–{years[-1]} годы. {extreme}",
                  chart_a + chart_b + chart_c + chart_d, foot)

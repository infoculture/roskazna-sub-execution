"""Постер 3. Время: тепловая карта расходов по месяцам, темп исполнения и баланс по годам, светлая тема.

Тепловая карта показывает, какая доля годовых расходов приходится на каждый месяц; неполный
текущий год считается в долях годового плана и помечен звёздочкой.
"""

from __future__ import annotations

import math

from common import *

TITLE = "Ритм года"
HEATMAP_YEARS = 20  # столько полных лет помещается в тепловую карту


def build() -> str:
    th = LIGHT
    ink, ink2, bg, grid, axis = th["ink"], th["ink2"], th["bg"], th["grid"], th["axis"]
    years = [y for y in range(YEAR - HEATMAP_YEARS + 1, YEAR + 1) if all(month_rec(y, m) for m in range(1, 13))]
    assert years and years[-1] == YEAR, f"нет полного набора месячных срезов за {YEAR} год"
    shares, pace = {}, {}
    for y in years:
        recs = [month_rec(y, m) for m in range(1, 13)]
        tot, prev, sh = recs[-1]["exp"], 0.0, []
        for r in recs:
            sh.append((r["exp"] - prev) / tot * 100)
            prev = r["exp"]
        shares[y] = sh
        pace[y] = [r["exp"] / r["exp_a"] * 100 for r in recs]
    avg = [sum(shares[y][m] for y in years) / len(years) for m in range(12)]
    dec = [shares[y][11] for y in years]
    # неполный текущий год: доли годового плана
    cur_sh, cur_pace = [], []
    if HAS_CUR:
        recs = [month_rec(CUR_YEAR, m) for m in range(1, CUR_MONTHS + 1)]
        assert all(recs), f"нет месячных срезов {CUR_YEAR} года"
        plan, prev = recs[-1]["exp_a"], 0.0
        for r in recs:
            cur_sh.append((r["exp"] - prev) / plan * 100)
            prev = r["exp"]
        cur_pace = [r["exp"] / r["exp_a"] * 100 for r in recs]

    # ---- тепловая карта
    o = []
    LC, RP, CH = 64, 29, 26  # колонка подписей, шаг строк, высота ячейки
    PX = (CW - LC) / 12
    lo_v, hi_v = 2, 21  # границы шкалы цвета, % годовых расходов
    col = lambda v: mix(ORANGE_SEQ_LIGHT, (v - lo_v) / (hi_v - lo_v))
    o.append(T(0, 22, "Какая доля годовых расходов приходится на каждый месяц, %", 22, 700, ink))
    lx = CW - 9 * 30 - 34
    o.append(T(lx - 8, 20, str(lo_v), 13, 500, ink2, "end"))
    for i, c in enumerate(ORANGE_SEQ_LIGHT):
        o.append(rect(lx + i * 30, 8, 28, 14, c, rx=3))
    o.append(T(lx + 9 * 30 + 6, 20, f"{hi_v}%", 13, 500, ink2))
    for m, name in enumerate(MONTHS):
        o.append(T(LC + m * PX + (PX - 3) / 2, 66, name.upper(), 12.5, 600, ink2, "middle", ls="0.07em"))

    def row(y, label, vals, bold=False):
        s = [T(LC - 12, y + CH / 2 + 5, label, 14, 700 if bold else 500, ink if bold else ink2, "end")]
        for m in range(12):
            x = LC + m * PX
            if m < len(vals):
                f = col(vals[m])
                s.append(rect(x, y, PX - 3, CH, f, rx=4))
                s.append(T(x + (PX - 3) / 2, y + CH / 2 + 5, num(vals[m], 1), 13.5, 700 if bold else 500,
                           text_on(f, dark=ink), "middle"))
            else:  # месяц ещё не наступил — пустая ячейка
                s.append(f'<rect x="{x + 0.5:.1f}" y="{y + 0.5:.1f}" width="{PX - 4:.1f}" height="{CH - 1}" rx="4" '
                         f'fill="none" stroke="{grid}" stroke-width="1"></rect>')
        return "".join(s)

    y = 78
    for yr in years:
        o.append(row(y, str(yr), shares[yr], bold=(yr == YEAR)))
        y += RP
    y += 8
    o.append(row(y, "среднее", avg, bold=True))
    y += RP
    if cur_sh:
        y += 8
        o.append(row(y, f"{CUR_YEAR}*", cur_sh))
        y += RP
        o.append(T(0, y + 22, f"* {CUR_YEAR} год — доля годового плана расходов по отчёту на {date_ru(CUR)}; "
                              "остальные годы — доля фактических расходов за год.", 13.5, 400, ink2))
    hm_h = y + 30
    hm = svg(392, hm_h, "".join(o),
             f"Тепловая карта: доля каждого месяца в годовых расходах консолидированных бюджетов субъектов РФ, "
             f"{years[0]}–{CUR_YEAR}")

    # ---- темп исполнения нарастающим итогом
    s = []
    L_, R_, T_, B_ = 40, 590, 76, 396
    X = lambda i: L_ + i / 12 * (R_ - L_)
    Y = lambda v: B_ - v / 100 * (B_ - T_)
    s.append(T(0, 22, "Расходы нарастающим итогом, % годового плана", 20, 700, ink))
    # легенда строкой под заголовком: подписи у самих линий не помещаются, когда срез близок к концу года
    lx = 0.0
    items = []
    if cur_pace:
        items.append(("dot", th["orange"], f"{CUR_YEAR}: ", f"{num(cur_pace[-1], 1)}% за {CUR_MONTHS} мес."))
    items.append(("dot", ink2, f"{YEAR}: ", f"{num(pace[YEAR][11], 1)}% за год"))
    items.append(("band", th["gray"], "", f"разброс за {years[0]}–{YEAR}"))
    for kind, color, strong, text in items:
        if kind == "dot":
            s.append(circle(lx + 6, 41, 5.5, color, bg))
            lx += 18
        else:
            s.append(f'<rect x="{lx:.1f}" y="35" width="18" height="12" rx="3" fill="{color}" fill-opacity="0.32"></rect>')
            lx += 26
        s.append(T2(lx, 46, [(strong, 14, 700, ink), (text, 14, 400, ink2)]))
        lx += (len(strong) + len(text)) * 7.9 + 22
    for v in (0, 25, 50, 75, 100):
        s.append(line(L_, Y(v), R_, Y(v), axis if v == 0 else grid, 1))
        s.append(T(L_ - 8, Y(v) + 4.5, str(v), 12.5, 500, ink2, "end"))
    for i, name in enumerate(MONTHS, 1):
        s.append(T(X(i), B_ + 22, name, 12.5, 500, ink2, "middle"))
    lo = [min(pace[yr][m] for yr in years) for m in range(12)]
    hi = [max(pace[yr][m] for yr in years) for m in range(12)]
    band = [(X(0), Y(0))] + [(X(m + 1), Y(hi[m])) for m in range(12)] + [(X(m + 1), Y(lo[m])) for m in reversed(range(12))]
    s.append('<path d="M' + " L".join(f"{a:.1f},{b:.1f}" for a, b in band) +
             f' Z" fill="{th["gray"]}" fill-opacity="0.32"></path>')
    s.append(line(X(0), Y(0), X(12), Y(100), ink2, 1.5, ' stroke-dasharray="6 4"'))
    s.append(T(X(5.6), Y(56), "если тратить равномерно", 13, 500, ink2, "end"))
    s.append(polyline([(X(0), Y(0))] + [(X(m + 1), Y(pace[YEAR][m])) for m in range(12)], ink2, 2))
    s.append(circle(X(12), Y(pace[YEAR][11]), 5, ink2, bg))
    if cur_pace:
        pts = [(X(0), Y(0))] + [(X(m + 1), Y(v)) for m, v in enumerate(cur_pace)]
        s.append(polyline(pts, th["orange"], 3))
        s.append(circle(*pts[-1], 6, th["orange"], bg))

    # ---- баланс по годам
    ys = sorted(ANNUAL)
    bal = {yr: (ANNUAL[yr]["inc"] - ANNUAL[yr]["exp"]) / ANNUAL[yr]["inc"] * 100 for yr in ys}
    top, bot = max(5, math.ceil(max(bal.values()) + 1.5)), min(-5, math.floor(min(bal.values()) - 1))
    L2, R2 = 742, CW
    Yb = lambda v: T_ + (top - v) / (top - bot) * (B_ - T_)
    s.append(T(706, 22, "Баланс бюджетов регионов по годам, % доходов", 20, 700, ink))
    s.append(T(706, 46, "Профицит — вверх, дефицит — вниз", 14, 400, ink2))
    for v in (5, 0, -5):
        s.append(line(L2, Yb(v), R2, Yb(v), axis if v == 0 else grid, 1))
        s.append(T(L2 - 8, Yb(v) + 4.5, num(v, 0, True) if v else "0", 12.5, 500, ink2, "end"))
    step = (R2 - L2) / len(ys)
    bw = min(16, step - 6)

    def is_peak(i):  # подписываем последний год и заметные локальные пики и провалы
        v = bal[ys[i]]
        near = [bal[ys[j]] for j in (i - 1, i + 1) if 0 <= j < len(ys)]
        return abs(v) >= 3.5 and all(abs(v) > abs(n) or (v > 0) != (n > 0) for n in near)

    for i, yr in enumerate(ys):
        v = bal[yr]
        x = L2 + i * step + (step - bw) / 2
        s.append(vbar(x, Yb(0), Yb(v), bw, th["blue"] if v >= 0 else th["orange"]))
        if yr == YEAR or is_peak(i):
            s.append(T(x + bw / 2, Yb(v) - 8 if v >= 0 else Yb(v) + 18, num(v, 1, True), 13,
                       700 if yr == YEAR else 600, ink, "middle"))
        if yr % 5 == 0:
            s.append(T(x + bw / 2, B_ + 22, str(yr), 12.5, 500, ink2, "middle"))
    bottom = svg(392 + hm_h + 44, 430, "".join(s),
                 "Темп исполнения расходов по месяцам и баланс бюджетов регионов по годам")

    typical = sum(avg[1:11]) / 10
    deck = (f"Кассовые расходы консолидированных бюджетов субъектов РФ по месяцам. В обычный месяц уходит около "
            f"{num(typical, 0)}% годовой суммы, в январе — меньше {math.ceil(max(shares[y][0] for y in years))}%, "
            f"в декабре — от {num(min(dec), 0)} до {num(max(dec), 0)}%.")
    return poster(th, f"Время · {ys[0]}–{CUR_YEAR} годы",
                  [f"{num(avg[11], 0)}% годовых расходов", "регионы тратят в декабре"], deck, hm + bottom,
                  "Месячные данные — сводный отчёт; где его нет, сумма отчётов субъектов.")

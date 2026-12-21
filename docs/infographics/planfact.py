"""Постер 4. План и факт: исполнение плана по разделам расходов и уровням бюджета, тёмная тема.

Шкала в каждой строке — доля исполненного годового плана за последний полный год; «гантель»
сравнивает темп на дату последнего среза с тем же срезом годом ранее.
"""

from __future__ import annotations

from common import *

TITLE = "План и факт"

# раздел → (название, название в предложном падеже для фразы «больше всего — в …»)
SECTIONS = {
    "0700": ("Образование", "образовании"),
    "0400": ("Национальная экономика", "национальной экономике"),
    "1000": ("Социальная политика", "социальной политике"),
    "0500": ("Жилищно-коммунальное хозяйство", "ЖКХ"),
    "0900": ("Здравоохранение", "здравоохранении"),
    "0100": ("Общегосударственные вопросы", "общегосударственных вопросах"),
    "0800": ("Культура и кинематография", "культуре"),
    "1100": ("Физическая культура и спорт", "спорте"),
    "0300": ("Нацбезопасность и правопорядок", "нацбезопасности"),
    "1300": ("Обслуживание долга", "обслуживании долга"),
    "0600": ("Охрана окружающей среды", "охране окружающей среды"),
    "1200": ("Средства массовой информации", "СМИ"),
    "0200": ("Национальная оборона", "национальной обороне"),
}
NOT_SHOWN = "1400"  # межбюджетные трансферты общего характера: в консолидированном бюджете почти ноль
LEVELS = [("subject", "Бюджеты субъектов РФ"), ("city_okrug", "Городские округа"),
          ("municipal_district", "Муниципальные районы"), ("municipal_okrug", "Муниципальные округа"),
          ("rural_settlement", "Сельские поселения"), ("urban_settlement", "Городские поселения")]
INTRACITY = ("intracity_mo", "city_okrug_div", "intracity_district")


def build() -> str:
    th = DARK
    ink, ink2, bg, grid, orange = th["ink"], th["ink2"], th["bg"], th["grid"], th["orange"]
    track = ORANGE_TRACK_DARK
    e_year, e_cur, e_prev = D["expense"][D_YEAR], D["expense"][D_CUR], D["expense"][D_PREV]
    pct = lambda pair: pair[0] / pair[1] * 100
    rows = [dict(code=c, name=nm, prep=prep, ex=e_year[c][0], pl=e_year[c][1], pct=pct(e_year[c]),
                 p_prev=pct(e_prev[c]), p_cur=pct(e_cur[c]))
            for c, (nm, prep) in SECTIONS.items()]
    rows.sort(key=lambda r: -r["ex"])
    a = ANNUAL[YEAR]
    unexec = a["exp_a"] - a["exp"]

    # ---- таблица-диаграмма по разделам
    o = []
    RP, Y0 = 50, 44
    xa, xm, mw, xp = 452, 492, 360, 868  # сумма, начало и ширина шкалы, процент
    xd0, xd1 = 1000, CW - 44  # область «гантелей»
    lo = min(nice_floor(min(min(r["p_prev"], r["p_cur"]) for r in rows), 10), 60)
    hi = max(nice_ceil(max(max(r["p_prev"], r["p_cur"]) for r in rows), 10), lo + 40)
    Xd = lambda v: xd0 + (v - lo) / (hi - lo) * (xd1 - xd0)
    hd = dict(size=12.5, w=600, fill=ink2, ls="0.07em")
    o.append(T(0, 20, "РАЗДЕЛ РАСХОДОВ", **hd))
    o.append(T(xa, 20, f"ИСПОЛНЕНО ЗА {YEAR}", anchor="end", **hd))
    o.append(T(xm, 20, f"ДОЛЯ ИСПОЛНЕННОГО ПЛАНА {YEAR} ГОДА", **hd))
    o.append(T(xd0 - 24, 20, f"{months_ru(CUR_MONTHS).upper()}: {CUR_YEAR - 1} → {CUR_YEAR}, % ПЛАНА", **hd))
    yb = Y0 + len(rows) * RP
    for v in range(int(lo), int(hi) + 1, 20):
        o.append(line(Xd(v), Y0, Xd(v), yb, grid, 1))
        o.append(T(Xd(v), yb + 22, f"{v}%", 12.5, 500, ink2, "middle"))
    for i, r in enumerate(rows):
        y = Y0 + i * RP
        yc = y + RP / 2
        o.append(line(0, y, CW, y, grid, 1))
        o.append(T(0, yc + 6, r["name"], 17, 600, ink))
        o.append(T(xa, yc + 6, money(r["ex"]), 17, 500, ink, "end"))
        o.append(rect(xm, yc - 6, mw, 12, track, rx=6))
        o.append(rect(xm, yc - 6, mw * min(r["pct"], 100) / 100, 12, orange, rx=6))
        o.append(T(xp, yc + 6, num(r["pct"], 1) + "%", 17, 700, ink))
        x0, x1 = Xd(r["p_prev"]), Xd(r["p_cur"])
        o.append(line(x0, yc, x1, yc, ink2, 2.5))
        o.append(circle(x0, yc, 5.5, bg, ink2))
        o.append(circle(x1, yc, 6.5, orange, bg))
        if r["p_cur"] >= r["p_prev"]:  # подпись — с внешней стороны от точки прошлого года
            o.append(T(x1 + 13, yc + 5, num(r["p_cur"], 0), 14, 600, ink))
        else:
            o.append(T(x1 - 13, yc + 5, num(r["p_cur"], 0), 14, 600, ink, "end"))
    o.append(line(0, yb, CW, yb, grid, 1))
    lx = xd0 - 24
    o.append(circle(lx + 7, yb + 50, 5.5, bg, ink2))
    o.append(T(lx + 20, yb + 55, f"на {date_ru(PREV, year=True)}", 13, 500, ink2))
    o.append(circle(lx + 167, yb + 50, 6.5, orange, bg))
    o.append(T(lx + 181, yb + 55, f"на {date_ru(CUR, year=True)}", 13, 500, ink2))
    o.append(T(0, yb + 55, f"Не показаны межбюджетные трансферты общего характера ({money(e_year[NOT_SHOWN][0])} ₽).",
               13, 400, ink2))
    t_h = yb + 64
    table = svg(392, t_h, "".join(o),
                f"Исполнение плана расходов по разделам за {YEAR} год и темп исполнения на {date_ru(CUR)} "
                f"{PREV.year} и {CUR.year} годов")

    # ---- уровни бюджета
    lv = D["levels"]
    lrows = [(nm, lv[k][0], lv[k][1]) for k, nm in LEVELS if k in lv]
    intra = [lv[k] for k in INTRACITY if k in lv]
    if intra:
        lrows.append(("Внутригородские образования", sum(x[0] for x in intra), sum(x[1] for x in intra)))
    s = []
    top2 = 392 + t_h + 44
    s.append(T(0, 22, f"Исполнение плана по уровням бюджета, {YEAR} год", 22, 700, ink))
    s.append(T(0, 48, f"До исключения трансфертов между уровнями ({money(lv['cons_subject_elim'][0])} ₽)", 14.5, 400, ink2))
    xa2, xm2, mw2 = 396, 428, 260
    for i, (nm, ex_, pl_) in enumerate(lrows):
        y = 72 + i * 46
        yc = y + 23
        s.append(line(0, y, 760, y, grid, 1))
        s.append(T(0, yc + 6, nm, 16.5, 600, ink))
        s.append(T(xa2, yc + 6, money(ex_), 16.5, 500, ink, "end"))
        s.append(rect(xm2, yc - 6, mw2, 12, track, rx=6))
        s.append(rect(xm2, yc - 6, mw2 * min(ex_ / pl_, 1), 12, orange, rx=6))
        s.append(T(xm2 + mw2 + 16, yc + 6, num(ex_ / pl_ * 100, 1) + "%", 16.5, 700, ink))
    l_h = 72 + len(lrows) * 46
    s.append(line(0, l_h, 760, l_h, grid, 1))
    lev = svg(top2, l_h + 8, "".join(s), f"Исполнение плана расходов по уровням бюджета, {YEAR} год", width=760)

    # ---- два факта
    def fact(big, text):
        return (f'<div style="border-top: 2px solid {ink}; padding-top: 16px">'
                f'<div style="font-size: 60px; font-weight: 800; letter-spacing: -0.02em; line-height: 1">{esc(big)}</div>'
                f'<div style="font-size: 16.5px; line-height: 1.45; color: {ink2}; margin-top: 12px">{esc(text)}</div></div>')

    rub = lambda v: f"{num(v, 0)}{NBSP}млрд{NBSP}₽"
    gaps = sorted(rows, key=lambda r: -(r["pl"] - r["ex"]))[:3]
    gap_txt = ", ".join(f"{g['prep']} ({rub(g['pl'] - g['ex'])})" for g in gaps)
    period = months_ru(CUR_MONTHS)
    d_prev, d_cur, d_full = e_prev["1300"][0], e_cur["1300"][0], e_year["1300"][0]
    if d_cur / d_prev >= 1.3:  # заметный рост расходов на долг — отдельный факт
        tail = ""
        if HAS_CUR and d_cur >= 1.05 * d_full:
            tail = f" Это уже больше, чем за весь {YEAR} год ({rub(d_full)})."
        elif HAS_CUR and d_cur >= 0.95 * d_full:
            tail = f" Это уже столько же, сколько за весь {YEAR} год ({rub(d_full)})."
        second = fact(f"×{num(d_cur / d_prev, 1)}",
                      f"выросли расходы на обслуживание долга за {period} {CUR_YEAR} года: {rub(d_cur)} против "
                      f"{rub(d_prev)} годом ранее.{tail}")
    else:
        m_cur, m_prev = month_rec(CUR_YEAR, CUR_MONTHS), month_rec(CUR_YEAR - 1, CUR_MONTHS)
        second = fact(f"{num(m_cur['exp'] / m_cur['exp_a'] * 100, 1)}%",
                      f"годового плана расходов исполнено за {period} {CUR_YEAR} года — против "
                      f"{num(m_prev['exp'] / m_prev['exp_a'] * 100, 1)}% годом ранее.")
    facts = (f'<div style="position: absolute; left: {M + 836}px; width: {CW - 836}px; top: {top2:.0f}px; display: flex; '
             f'flex-direction: column; gap: 30px">'
             + fact(f"{money(unexec)} ₽",
                    f"плановых расходов {YEAR} года остались неисполненными. Больше всего — в {gap_txt}.")
             + second + "</div>")

    deck = (f"Расходы консолидированных бюджетов субъектов РФ за {YEAR} год исполнены на "
            f"{num(a['exp'] / a['exp_a'] * 100, 1)}% годового плана. По разделам и уровням бюджета — где план выполнен, "
            f"а где нет" + (f", и как идёт {CUR_YEAR} год." if HAS_CUR else "."))
    return poster(th, f"План и факт · {YEAR}–{CUR_YEAR} годы" if HAS_CUR else f"План и факт · {YEAR} год",
                  ["Регионы не потратили", f"{money(unexec, 1)} рублей из плана"], deck, table + lev + facts)

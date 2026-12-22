"""Постер 1. Поток: откуда пришли и куда ушли деньги (диаграмма Sankey), светлая тема.

Слева — источники доходов и покрытия дефицита, справа — расходы по разделам (и профицит,
если он есть) за последний полный год. Ширина потока пропорциональна сумме.
"""

from __future__ import annotations

from common import *

TITLE = "Поток: откуда и куда"

OWN = [("Налог на доходы физлиц", ["10102000010000110"]),
       ("Налог на прибыль организаций", ["10101000000000110"]),
       ("Неналоговые доходы", [f"1{n}00000000000000" for n in range(11, 19)]),
       ("Налоги на имущество", ["10600000000000000"]),
       ("Налоги на совокупный доход", ["10500000000000000"]),
       ("Акцизы", ["10300000000000000"]),
       ("Прочие налоги и сборы", ["10400000000000000", "10700000000000000", "10800000000000000",
                                  "10900000000000000"])]
TRANSFERS = [("Субсидии", ["20220000000000150"]), ("Дотации", ["20210000000000150"]),
             ("Субвенции и иные трансферты", ["20230000000000150", "20240000000000150"])]
SECTIONS = [("Образование", ["0700"]), ("Национальная экономика", ["0400"]), ("Социальная политика", ["1000"]),
            ("Жилищно-коммунальное хозяйство", ["0500"]), ("Здравоохранение", ["0900"]),
            ("Общегосударственные вопросы", ["0100"]), ("Культура и кинематография", ["0800"]),
            ("Физическая культура и спорт", ["1100"]), ("Нацбезопасность и правопорядок", ["0300"]),
            ("Обслуживание долга", ["1300"]),
            ("Экология, СМИ, оборона и др.", ["0600", "1200", "0200", "1400"])]


def build() -> str:
    th = LIGHT
    ink, ink2 = th["ink"], th["ink2"]
    inc, ex = D["income"], D["expense"][D_YEAR]
    I = lambda codes: sum(inc.get(k) or 0.0 for k in codes)
    E = lambda codes: sum((ex.get(k) or [0.0])[0] or 0.0 for k in codes)
    a, prev = ANNUAL[YEAR], ANNUAL[YEAR - 1]
    INC, EXP = a["inc"], a["exp"]
    BAL = INC - EXP
    total = max(INC, EXP)  # высота «ствола»: расходы при дефиците, доходы при профиците

    own = sorted(((n, I(c)) for n, c in OWN), key=lambda t: -t[1])
    tr = sorted(((n, I(c)) for n, c in TRANSFERS), key=lambda t: -t[1])
    tr.append(("Прочие безвозмездные", I(["20000000000000000"]) - sum(v for _, v in tr)))
    own_sum, tr_sum = sum(v for _, v in own), sum(v for _, v in tr)
    assert abs(own_sum - I(["10000000000000000"])) < 1, "виды доходов не сходятся с итогом налоговых и неналоговых"
    assert abs(own_sum + tr_sum - INC) < 1, "доходы по видам не сходятся с итогом доходов"
    sec = sorted(((n, E(c)) for n, c in SECTIONS), key=lambda t: -t[1])
    assert abs(sum(v for _, v in sec) - EXP) < 1, "расходы по разделам не сходятся с итогом расходов"

    left = ([dict(name=n, v=v, group="own", share=v / INC) for n, v in own] +
            [dict(name=n, v=v, group="tr", share=v / INC) for n, v in tr])
    right = [dict(name=n, v=v, group="exp", share=v / EXP) for n, v in sec]
    if BAL < 0:
        left.append(dict(name="Займы и остатки на счетах", v=-BAL, group="bal", share=-BAL / EXP, of="расходов"))
    elif BAL > 0:
        right.append(dict(name="Остаток после расходов", v=BAL, group="bal", share=BAL / INC, of="доходов"))

    SVG_TOP, SVG_H = 540, 1100
    y0, avail = 52, SVG_H - 52 - 6
    xL, xR, nw, tw = 340, CW - 400, 14, 18  # узлы слева и справа, ширина узла и ствола
    xT = (xL + nw + xR) / 2 - tw / 2
    GROUP_GAP = 50  # между группами узлов — место для подзаголовка группы

    def layout(nodes, k):
        y, prev_n = y0, None
        for n in nodes:
            h = n["v"] * k
            lh = 46 if h >= 46 else 24  # высота подписи: две строки или одна
            if prev_n is not None:
                if n["group"] != prev_n["group"]:
                    y += GROUP_GAP
                else:  # зазор не меньше 10 px и такой, чтобы подписи соседей не сталкивались
                    y += max(10, (lh + prev_n["lh"]) / 2 + 4 - (h + prev_n["h"]) / 2)
            n.update(y=y, h=h, lh=lh)
            y += h
            prev_n = n
        return y - y0

    k = (avail - 200) / total
    for _ in range(8):  # подобрать масштаб так, чтобы более высокая сторона заняла всю высоту
        k *= avail / max(layout(left, k), layout(right, k))
    hl, hr = layout(left, k), layout(right, k)
    stack = max(hl, hr)
    for nodes, hh in ((left, hl), (right, hr)):
        for n in nodes:
            n["y"] += (stack - hh) / 2
    tH = total * k
    tY = y0 + (stack - tH) / 2

    col = {"own": th["blue_d"], "tr": th["blue_l"], "bal": th["slate"], "exp": th["orange"]}
    op = {"own": 0.30, "tr": 0.42, "bal": 0.30, "exp": 0.30}
    out = []

    def ribbon(x0, ya, x1, yb, h, fill, opacity):
        xm = (x0 + x1) / 2
        d = (f"M{x0:.1f},{ya:.1f} C{xm:.1f},{ya:.1f} {xm:.1f},{yb:.1f} {x1:.1f},{yb:.1f} "
             f"L{x1:.1f},{yb + h:.1f} C{xm:.1f},{yb + h:.1f} {xm:.1f},{ya + h:.1f} {x0:.1f},{ya + h:.1f} Z")
        return f'<path d="{d}" fill="{fill}" fill-opacity="{opacity}"></path>'

    t = tY
    for n in left:
        out.append(ribbon(xL + nw, n["y"], xT, t, n["h"], col[n["group"]], op[n["group"]]))
        t += n["h"]
    t = tY
    for n in right:
        out.append(ribbon(xT + tw, t, xR, n["y"], n["h"], col[n["group"]], op[n["group"]]))
        t += n["h"]
    for nodes, x in ((left, xL), (right, xR)):
        for n in nodes:
            out.append(rect(x, n["y"], nw, max(n["h"], 2), col[n["group"]], rx=2))
    out.append(rect(xT, tY, tw, tH, ink, rx=3))

    def label(n, x, anchor):
        yc = n["y"] + n["h"] / 2
        if n["lh"] > 24:
            val = money(n["v"]) + " · " + num(n["share"] * 100, 1) + "%" + (" " + n["of"] if "of" in n else "")
            return T(x, yc - 3, n["name"], 18, 600, ink, anchor) + T(x, yc + 19, val, 15, 400, ink2, anchor)
        return T2(x, yc + 5.5, [(n["name"], 16, 600, ink), (NBSP * 2 + money(n["v"]), 15, 400, ink2)], anchor)

    for n in left:
        out.append(label(n, xL - 14, "end"))
    for n in right:
        out.append(label(n, xR + nw + 14, "start"))

    def head(nodes, group, text, x, anchor):
        first = next((n for n in nodes if n["group"] == group), None)
        return T(x, first["y"] - 14, text, 12.5, 600, ink2, anchor, ls="0.07em") if first else ""

    bal_word = "ДЕФИЦИТ" if BAL < 0 else "ПРОФИЦИТ"
    out.append(head(left, "own", f"НАЛОГОВЫЕ И НЕНАЛОГОВЫЕ · {money(own_sum).upper()}", xL + nw, "end"))
    out.append(head(left, "tr", f"БЕЗВОЗМЕЗДНЫЕ ПОСТУПЛЕНИЯ · {money(tr_sum).upper()}", xL + nw, "end"))
    out.append(head(left, "bal", f"{bal_word} · {money(abs(BAL)).upper()}", xL + nw, "end"))
    out.append(head(right, "exp", f"РАСХОДЫ ПО РАЗДЕЛАМ · {money(EXP).upper()}", xR, "start"))
    out.append(head(right, "bal", f"{bal_word} · {money(abs(BAL)).upper()}", xR, "start"))

    # ---- ряд ключевых чисел
    def kpi(label_, big, unit, note, swatch=None, cur_note=""):
        sw = (f'<span style="display: inline-block; width: 11px; height: 11px; border-radius: 3px; '
              f'background: {swatch}; margin-right: 8px"></span>') if swatch else ""
        return (f'<div style="border-top: 2px solid {ink}; padding-top: 14px">'
                f'<div style="font-size: 15px; font-weight: 600; color: {ink2}">{sw}{esc(label_)}</div>'
                f'<div style="font-size: 48px; font-weight: 700; letter-spacing: -0.02em; line-height: 1.1; margin-top: 6px">'
                f'{esc(big)} <span style="font-size: 22px; font-weight: 600; letter-spacing: 0">{esc(unit)}</span></div>'
                f'<div style="font-size: 15px; color: {ink2}; margin-top: 6px">{esc(note)}</div>'
                + (f'<div style="font-size: 15px; font-weight: 600; margin-top: 4px">{esc(cur_note)}</div>' if cur_note else "")
                + "</div>")

    balances = {y: v["inc"] - v["exp"] for y, v in ANNUAL.items()}
    if BAL < 0 and BAL == min(balances.values()):
        bal_note = f"максимум в рублях с {min(ANNUAL)} года"
    elif BAL > 0 and BAL == max(balances.values()):
        bal_note = f"максимум в рублях с {min(ANNUAL)} года"
    else:
        pb = balances[YEAR - 1]
        bal_note = f"в {YEAR - 1} году — {'дефицит' if pb < 0 else 'профицит'} {money(abs(pb))} ₽"
    # вторая строка под числом — с начала текущего года, рост к тем же месяцам прошлого года
    Y, c_inc, c_exp, c_bal, c_plan = ytd(), "", "", "", ""
    if Y:
        cur, was = Y["cur"], Y["prev"]
        per = f"{CUR_MONTHS} мес. {CUR_YEAR}: "
        c_inc = f"{per}{num(cur['inc'] / 1000, 2)} трлн, {num((cur['inc'] / was['inc'] - 1) * 100, 1, True)}%"
        c_exp = f"{per}{num(cur['exp'] / 1000, 2)} трлн, {num((cur['exp'] / was['exp'] - 1) * 100, 1, True)}%"
        b = cur["inc"] - cur["exp"]
        c_bal = f"{per}{'дефицит' if b < 0 else 'профицит'} {money(abs(b))}"
        m = month_rec(CUR_YEAR, CUR_MONTHS)
        c_plan = f"{per}{num(m['exp'] / m['exp_a'] * 100, 1)}% плана"
    kpis = (f'<div style="position: absolute; left: {M}px; right: {M}px; top: 384px; display: grid; '
            f'grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 32px">'
            + kpi("Доходы", num(INC / 1000, 2), "трлн ₽",
                  f"{num((INC / prev['inc'] - 1) * 100, 1, True)}% к {YEAR - 1} году", th["blue_d"], c_inc)
            + kpi("Расходы", num(EXP / 1000, 2), "трлн ₽",
                  f"{num((EXP / prev['exp'] - 1) * 100, 1, True)}% к {YEAR - 1} году", th["orange"], c_exp)
            + kpi(f"{bal_word.capitalize()}, {num(abs(BAL) / INC * 100, 1)}% доходов", num(abs(BAL) / 1000, 2),
                  "трлн ₽", bal_note, th["slate"], c_bal)
            + kpi("Исполнение плана расходов", num(EXP / a["exp_a"] * 100, 1), "%",
                  f"план — {num(a['exp_a'] / 1000, 2)} трлн ₽", None, c_plan)
            + "</div>")
    body = kpis + svg(SVG_TOP, SVG_H, "".join(out),
                      f"Диаграмма потоков: источники доходов консолидированных бюджетов субъектов РФ "
                      f"и расходы по разделам, {YEAR} год")
    deck = (f"Консолидированные бюджеты субъектов РФ за {YEAR} год. Слева — источники доходов"
            + (" и покрытия дефицита" if BAL < 0 else "") + ", справа — расходы по разделам"
            + (" и профицит" if BAL > 0 else "") + ". Ширина потока пропорциональна сумме.")
    foot = f"Данные {CUR_YEAR} года — на {date_ru(CUR)}, рост — год к году." if Y else ""
    if Y and Y["cur"]["inc"] > Y["cur"]["exp"]:  # за 2006–2025 гг. баланс к концу года ухудшался всегда
        foot = foot[:-1] + "; к концу года профицит обычно сокращается."
    return poster(th, f"Потоки · {YEAR} год",
                  ["Откуда пришли и куда ушли", f"{num(total / 1000, 1)} трлн рублей"], deck, body, foot)

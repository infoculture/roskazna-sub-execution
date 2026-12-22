"""Общие части генератора инфографики: данные, периоды, числа, цвета, SVG, каркас постера."""

from __future__ import annotations

import datetime
import html
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = json.loads((HERE / "data.json").read_text(encoding="utf-8"))

# ---------- периоды (из data.json, см. extract.py) ----------
YEAR: int = D["meta"]["year"]  # последний полный год
CUR = datetime.date.fromisoformat(D["meta"]["cur_date"])  # дата последнего среза («на 1 …»)
CUR_MONTHS = CUR.month - 1 or 12  # сколько месяцев года закрыто последним срезом
CUR_YEAR = CUR.year if CUR.month > 1 else CUR.year - 1
HAS_CUR = CUR_YEAR > YEAR  # после последнего полного года есть срез внутри года
PREV = CUR.replace(year=CUR.year - 1)  # тот же срез годом ранее
D_YEAR, D_CUR, D_PREV = f"{YEAR + 1}-01-01", CUR.isoformat(), PREV.isoformat()

ANNUAL = {int(y): dict(inc=v[0], exp=v[1], exp_a=v[2]) for y, v in D["annual"].items()}
REGIONS: dict = D["regions"]
# баланс с 2000 г.: {год: [доходы, доходы − расходы]}, млрд руб.; регионы — в нынешних границах
BALANCE = {int(y): v for y, v in D["balance"].items()}
BALANCE_REGIONS = {c: dict(okrug=r["okrug"], years={int(y): v for y, v in r["years"].items()})
                   for c, r in D["balance_regions"].items()}
# код региона → (лет с дефицитом, лет в отчётности)
DEFICIT_YEARS = {c: (sum(1 for v in r["years"].values() if v[1] < 0), len(r["years"])) for c, r in BALANCE_REGIONS.items()}

MONTHS = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"]
MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября",
              "октября", "ноября", "декабря"]


def month_rec(year: int, m: int) -> dict | None:
    """Расходы нарастающим итогом за m месяцев года (отчёт на 1-е число следующего месяца)."""
    d = datetime.date(year + (1 if m == 12 else 0), m % 12 + 1, 1).isoformat()
    v = D["monthly"].get(d)
    return dict(exp=v[0], exp_a=v[1]) if v else None


def ytd(codes=None) -> dict | None:
    """Итоги с начала текущего года (cur) и за те же месяцы годом ранее (prev), сумма по территориям."""
    rows = [v for c, v in D["regions_ytd"].items() if codes is None or c in codes]
    if not (HAS_CUR and rows):
        return None
    tot = [sum(v[i] for v in rows) for i in range(4)]
    return dict(cur=dict(inc=tot[0], exp=tot[1]), prev=dict(inc=tot[2], exp=tot[3]))


def plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


def months_ru(n: int) -> str:
    return f"{n} {plural(n, 'месяц', 'месяца', 'месяцев')}"


def date_ru(d: datetime.date, year: bool = False) -> str:
    return f"{d.day} {MONTHS_GEN[d.month - 1]}" + (f" {d.year}" if year else "")


_SHORT = {
    "39": "Кузбасс", "16": "Якутия", "10": "Северная Осетия", "13": "Удмуртия", "15": "Чувашия",
    "04": "Кабардино-Балкария", "79": "Карачаево-Черкесия", "94": "Чечня", "82": "ДНР", "83": "ЛНР",
    "87": "ХМАО", "90": "ЯНАО", "84": "Ненецкий АО", "88": "Чукотский АО", "78": "Еврейская АО",
    "72": "Санкт-Петербург", "73": "Москва", "74": "Севастополь", "77": "Респ. Алтай",
}


def short_name(code: str) -> str:
    if code in _SHORT:
        return _SHORT[code]
    return re.sub(r"^Республика ", "", REGIONS[code]["name"]).replace(" область", " обл.")


# ---------- размеры и шрифт ----------
W, H, M = 1440, 1800, 72
CW = W - 2 * M
NBSP = "\u00a0"
MINUS = "\u2212"
FONT = "'Golos Text', system-ui, -apple-system, 'Segoe UI', sans-serif"
FONT_LINK = "https://fonts.googleapis.com/css2?family=Golos+Text:wght@400..900&display=swap"


def esc(s) -> str:
    return html.escape(str(s), quote=True)


# ---------- числа ----------
def num(x: float, dec: int = 1, sign: bool = False) -> str:
    """Число с десятичной запятой; минус — типографский, ноль — без знака."""
    r = round(abs(x), dec)
    s = f"{r:,.{dec}f}".replace(",", NBSP).replace(".", ",")
    if r == 0:
        return s
    if x < 0:
        return MINUS + s
    return ("+" + s) if sign else s


def money(bn: float, dec_trn: int = 2) -> str:
    """млрд руб. → «6,42 трлн» / «380 млрд»."""
    if abs(bn) >= 1000:
        return num(bn / 1000, dec_trn) + NBSP + "трлн"
    return num(bn, 0) + NBSP + "млрд"


def nice_floor(v: float, step: float) -> float:
    return math.floor(v / step) * step


def nice_ceil(v: float, step: float) -> float:
    return math.ceil(v / step) * step


# ---------- цвет (OKLCH → sRGB) ----------
def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def hex_rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))


def hex_oklab(hx: str) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in hex_rgb(hx))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _oklab_linear(L: float, a: float, b: float) -> tuple[float, float, float]:
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (+4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklab_hex(L: float, a: float, b: float) -> str:
    return "#%02x%02x%02x" % tuple(round(255 * min(1, max(0, _gam(max(0, v))))) for v in _oklab_linear(L, a, b))


def oklch_hex(L: float, C: float, h: float) -> str:
    """OKLCH → hex; если цвет вне sRGB, насыщенность снижается до границы охвата."""
    for _ in range(80):
        a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
        if all(-0.0005 <= v <= 1.0005 for v in _oklab_linear(L, a, b)):
            break
        C *= 0.97
    return oklab_hex(L, a, b)


def hue_of(hx: str) -> float:
    _, a, b = hex_oklab(hx)
    return math.degrees(math.atan2(b, a)) % 360


def lum(hx: str) -> float:
    r, g, b = (_lin(c) for c in hex_rgb(hx))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(stops: list[str], t: float) -> str:
    """Интерполяция по списку цветов в OKLab, t в 0..1."""
    t = min(1, max(0, t))
    x = t * (len(stops) - 1)
    i = min(int(x), len(stops) - 2)
    A, B = hex_oklab(stops[i]), hex_oklab(stops[i + 1])
    return oklab_hex(*(A[k] + (B[k] - A[k]) * (x - i) for k in range(3)))


def text_on(fill: str, dark: str = "#0B1422", light: str = "#FFFFFF") -> str:
    """Цвет подписи внутри заливки — тот, что контрастнее."""
    return dark if contrast(fill, dark) >= contrast(fill, light) else light


# Палитра: синий — доходы и профицит, оранжевый — расходы и дефицит. Пары проверены на различимость
# при дальтонизме; оранжевый на светлом фоне слабее 3:1, поэтому все значения подписаны.
BLUE_H = hue_of("#257de0")
ORANGE_H = hue_of("#f47230")

LIGHT = dict(bg="#F3F5F8", ink="#0F1C2E", ink2="#4B5B70", grid="#DCE2EA", axis="#B4BECB",
             blue="#257de0", orange="#f47230", gray="#8894A6",
             blue_d="#1b64be", blue_l="#6aabf1", slate="#5E6A7D")
DARK = dict(bg="#0B1422", ink="#EEF2F7", ink2="#A3B1C4", grid="#1E2A3D", axis="#3A4960",
            blue="#338ced", orange="#e76624", gray="#6F7E94")

# Последовательная оранжевая шкала для светлой темы: светлее → темнее
ORANGE_SEQ_LIGHT = [oklch_hex(L, C, ORANGE_H) for L, C in
                    [(0.93, 0.05), (0.885, 0.08), (0.835, 0.115), (0.775, 0.15), (0.715, 0.175),
                     (0.65, 0.18), (0.58, 0.165), (0.50, 0.145), (0.42, 0.12)]]
# Расходящаяся шкала для тёмной темы: дефицит (оранжевый, ярче — глубже) — нейтраль — профицит (синий)
DIV_DARK = dict(
    o4=oklch_hex(0.80, 0.150, ORANGE_H), o3=oklch_hex(0.68, 0.170, ORANGE_H),
    o2=oklch_hex(0.56, 0.150, ORANGE_H), o1=oklch_hex(0.44, 0.105, ORANGE_H),
    n=oklch_hex(0.34, 0.022, 255),
    b1=oklch_hex(0.50, 0.130, BLUE_H), b2=oklch_hex(0.70, 0.150, BLUE_H))
ORANGE_TRACK_DARK = oklch_hex(0.36, 0.07, ORANGE_H)  # незаполненная часть шкалы исполнения


# ---------- SVG ----------
def T(x, y, s, size=14, w=400, fill="#000", anchor="start", ls=None) -> str:
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    l = f' letter-spacing="{ls}"' if ls else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{w}" fill="{fill}"{a}{l}>{esc(s)}</text>'


def T2(x, y, parts, anchor="start") -> str:
    """Строка из нескольких начертаний: parts = [(текст, кегль, насыщенность, цвет), …]."""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    inner = "".join(f'<tspan font-size="{sz}" font-weight="{w}" fill="{f}">{esc(s)}</tspan>' for s, sz, w, f in parts)
    return f'<text x="{x:.1f}" y="{y:.1f}"{a}>{inner}</text>'


def rect(x, y, w, h, fill, rx=0) -> str:
    r = f' rx="{rx}"' if rx else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(0, w):.1f}" height="{max(0, h):.1f}"{r} fill="{fill}"></rect>'


def line(x1, y1, x2, y2, stroke, sw=1, extra="") -> str:
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
            f'stroke-width="{sw}"{extra}></line>')


def circle(cx, cy, r, fill, stroke, sw=2) -> str:
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"></circle>'


def polyline(pts, stroke, sw) -> str:
    d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    return (f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" '
            f'stroke-linecap="round"></path>')


def hbar(x, y, w, h, fill, r=4) -> str:
    """Горизонтальный столбик: прямой край у базовой линии, скруглённый конец данных."""
    w = max(0.0, w)
    r = min(r, w, h / 2)
    d = (f"M{x:.1f},{y:.1f} H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} "
         f"V{y + h - r:.1f} Q{x + w:.1f},{y + h:.1f} {x + w - r:.1f},{y + h:.1f} H{x:.1f} Z")
    return f'<path d="{d}" fill="{fill}"></path>'


def vbar(x, y0, y1, w, fill, r=4) -> str:
    """Вертикальный столбик от базовой линии y0 до y1 (вверх или вниз), скруглён у конца данных."""
    r = min(r, w / 2, abs(y1 - y0))
    k = 1 if y1 <= y0 else -1  # вверх: конец данных выше базовой линии
    d = (f"M{x:.1f},{y0:.1f} V{y1 + k * r:.1f} Q{x:.1f},{y1:.1f} {x + r:.1f},{y1:.1f} H{x + w - r:.1f} "
         f"Q{x + w:.1f},{y1:.1f} {x + w:.1f},{y1 + k * r:.1f} V{y0:.1f} Z")
    return f'<path d="{d}" fill="{fill}"></path>'


def svg(top, height, body, label, left=M, width=CW) -> str:
    return (f'<svg role="img" aria-label="{esc(label)}" width="{width}" height="{height:.0f}" '
            f'viewBox="0 0 {width} {height:.0f}" style="position: absolute; left: {left}px; top: {top:.0f}px; '
            f'overflow: visible">{body}</svg>')


# ---------- каркас постера и страницы ----------
SOURCE = ("Источник: Федеральное казначейство, отчёты об исполнении консолидированных бюджетов субъектов РФ "
          f"(ф.{NBSP}0503317); расчёты по базе roskazna_kbs. Бюджеты субъектов и муниципалитетов "
          "без территориальных фондов ОМС.")


def poster(th: dict, kicker: str, h1_lines: list[str], deck: str, body: str, footer_extra: str = "",
           now: str = "", height: int = H) -> str:
    bg, ink, ink2, grid = th["bg"], th["ink"], th["ink2"], th["grid"]
    h1 = "<br>".join(esc(l) for l in h1_lines)
    src = SOURCE + (" " + footer_extra if footer_extra else "")
    # строка о текущем годе под подзаголовком
    now_p = (f'\n<p style="margin: 8px 0 0 0; font-size: 20px; line-height: 1.4; font-weight: 600">{esc(now)}</p>'
             if now else "")
    return f'''<div style="width: {W}px; height: {height}px; box-sizing: border-box; position: relative; overflow: hidden; background: {bg}; color: {ink}; font-family: {FONT}; padding: 64px {M}px 0 {M}px">
<div style="display: flex; justify-content: space-between; align-items: baseline; gap: 24px; font-size: 15px; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase; color: {ink2}">
<div>Бюджеты регионов России</div>
<div>{esc(kicker)}</div>
</div>
<h1 style="margin: 26px 0 0 0; font-size: 72px; line-height: 1.03; font-weight: 800; letter-spacing: -0.022em">{h1}</h1>
<p style="margin: 22px 0 0 0; font-size: 22px; line-height: 1.4; color: {ink2}; max-width: 1080px">{esc(deck)}</p>{now_p}
{body}
<div style="position: absolute; left: {M}px; right: {M}px; bottom: 44px; border-top: 1px solid {grid}; padding-top: 16px; font-size: 14px; line-height: 1.45; color: {ink2}">{esc(src)}</div>
</div>'''


def html_page(title: str, inner: str) -> str:
    """Самостоятельная HTML-страница постера (из неё снимается PNG)."""
    return f'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<link href="{FONT_LINK}" rel="stylesheet">
<style>body{{margin:0}}</style>
</head>
<body>
{inner}
</body>
</html>
'''


def canvas_page(title: str, inner: str, height: int = H) -> str:
    """Артборд для холста Claude Design (.dc.html): та же вёрстка в обёртке компонента."""
    return f'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>{esc(title)}</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link href="{FONT_LINK}" rel="stylesheet">
<style>
body{{margin:0}}
</style>
</helmet>
{inner}
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{{"$preview":{{"width":{W},"height":{height}}}}}'>
class Component extends DCLogic {{
renderVals() {{
return {{}};
}}
}}
</script>
</body>
</html>
'''

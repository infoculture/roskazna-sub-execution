"""Инфографика об исполнении бюджетов регионов → docs/infographics/*.png.

    python docs/infographics/build.py                # постеры из data.json
    python docs/infographics/build.py --extract      # сначала обновить data.json из БД (нужен duckdb)
    python docs/infographics/build.py --html out/    # сохранить и самостоятельные HTML-страницы
    python docs/infographics/build.py --no-png       # только проверить, что постеры собираются

Шесть постеров шириной 1440: поток доходов и расходов, плиточная карта регионов, ритм года,
план и факт, динамика дефицита в целом и по каждому региону (высота 1800, у последнего больше). Вёрстка — HTML с SVG, собирается без сторонних библиотек; PNG снимает локальный
браузер на Chromium (Chrome, Edge) в режиме без окна. Шрифт Golos Text берётся с Google Fonts,
поэтому для PNG нужен интернет: без него браузер подставит системный шрифт.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

# имя файла в репозитории, имя артборда на холсте Claude Design, модуль постера
POSTERS = [("1-flow", "Main", "flow"), ("2-regions", "Map", "regions"),
           ("3-rhythm", "Rhythm", "rhythm"), ("4-plan-fact", "PlanFact", "planfact"),
           ("5-deficit", "Deficit", "deficit"), ("6-deficit-regions", "DeficitRegions", "deficit_regions")]


def find_browser(explicit: str | None) -> str:
    candidates = [explicit, os.environ.get("CHROME_BIN")]
    if sys.platform == "win32":
        for base in (os.environ.get("PROGRAMFILES(X86)"), os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
            if base:
                candidates += [rf"{base}\Microsoft\Edge\Application\msedge.exe",
                               rf"{base}\Google\Chrome\Application\chrome.exe"]
    elif sys.platform == "darwin":
        candidates += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                       "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                       "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    candidates += [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "chrome")]
    for c in candidates:
        if c and Path(c).exists():
            return c
    sys.exit("Не найден Chrome, Edge или Chromium: укажите путь через --browser или переменную CHROME_BIN "
             "(или запустите с --no-png).")


def screenshot(browser: str, page: Path, png: Path, width: int, height: int, scale: float) -> None:
    """PNG страницы. Браузер под Windows иногда завершается раньше, чем допишет файл, — ждём и повторяем."""
    png.unlink(missing_ok=True)
    for _ in range(4):
        with tempfile.TemporaryDirectory(prefix="infographics-profile-", ignore_cleanup_errors=True) as profile:
            subprocess.run([browser, "--headless", "--disable-gpu", "--hide-scrollbars",
                            f"--force-device-scale-factor={scale}", f"--window-size={width},{height}",
                            "--virtual-time-budget=9000", f"--user-data-dir={profile}",
                            f"--screenshot={png}", page.as_uri()],
                           capture_output=True, timeout=180, check=False)
            for _ in range(20):
                if png.exists() and png.stat().st_size > 0:
                    return
                time.sleep(0.5)
    sys.exit(f"Браузер не сохранил {png.name}: проверьте, что {browser} запускается с --headless.")


def main() -> None:
    ap = argparse.ArgumentParser(description="Инфографика об исполнении бюджетов регионов")
    ap.add_argument("--extract", nargs="?", const="", metavar="БД",
                    help="обновить data.json из БД (по умолчанию data/db/roskazna_kbs.duckdb)")
    ap.add_argument("--out", type=Path, default=HERE, help="куда писать PNG (по умолчанию docs/infographics)")
    ap.add_argument("--html", type=Path, metavar="DIR", help="сохранить самостоятельные HTML-страницы постеров")
    ap.add_argument("--canvas", type=Path, metavar="DIR", help="сохранить артборды .dc.html для холста Claude Design")
    ap.add_argument("--no-png", action="store_true", help="не снимать PNG")
    ap.add_argument("--scale", type=float, default=1, help="множитель размера PNG: 1 — 1440×1800, 2 — 2880×3600")
    ap.add_argument("--browser", help="путь к Chrome, Edge или Chromium")
    args = ap.parse_args()

    sys.path.insert(0, str(HERE))
    if args.extract is not None:
        import extract
        data = extract.extract(Path(args.extract) if args.extract else extract.DEFAULT_DB)
        extract.dump(data)
        print(f"data.json: год {data['meta']['year']}, срез на {data['meta']['cur_date']}")

    import common  # читает data.json — поэтому после выгрузки
    import importlib

    pages = []
    for name, artboard, module in POSTERS:
        mod = importlib.import_module(module)
        inner = mod.build()
        assert "{{" not in inner, f"{module}: «{{{{» в разметке сломает артборд холста"
        pages.append((name, artboard, mod.TITLE, inner, getattr(mod, "HEIGHT", common.H)))

    browser = None if args.no_png else find_browser(args.browser)
    with tempfile.TemporaryDirectory(prefix="infographics-") as tmp:
        html_dir = args.html or Path(tmp)
        html_dir.mkdir(parents=True, exist_ok=True)
        args.out.mkdir(parents=True, exist_ok=True)
        for name, artboard, title, inner, height in pages:
            page = (html_dir / f"{name}.html").resolve()
            page.write_text(common.html_page(title, inner), encoding="utf-8", newline="\n")
            if args.canvas:
                args.canvas.mkdir(parents=True, exist_ok=True)
                (args.canvas / f"{artboard}.dc.html").write_text(common.canvas_page(title, inner, height), encoding="utf-8",
                                                                 newline="\n")
            if browser:
                png = (args.out / f"{name}.png").resolve()
                screenshot(browser, page, png, common.W, height, args.scale)
                print(f"{png.name}: {png.stat().st_size // 1024} КБ")
            else:
                print(f"{name}: собран ({len(inner) // 1024} КБ разметки)")


if __name__ == "__main__":
    main()

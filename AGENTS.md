# Заметки для сопровождающих (людей и агентов)

Репозиторий собирает отчёты Казначейства об исполнении **консолидированных бюджетов
субъектов РФ** (ф. 0503317, 0503320, 0503321, 0503323; до 2005 г. — ф. 0524100) в DuckDB.
Федеральный бюджет — другой раздел портала и другой репозиторий (`roskazna-fb-execution`).

## Правила

* Запросы к roskazna.gov.ru — только последовательно, не чаще раза в 2 с, через
  `ROSKAZNA_PROXY` (портал отвечает только российским IP). Проверку TLS не отключать:
  сертификаты Минцифры лежат в `certs/`.
* Не обходить защиту портала (подмена браузерных заголовков, headless-браузеры).
* Сырые данные (`data/raw`, `data/db`, `data/export`) в git не коммитить; реестры
  `data/catalog/*.csv` — коммитить.
* Новый вариант макета — правка правил в `dims.py` / `layout.py` / `territory.py` /
  `chess.py` + тест в `tests/`. Не вводить «магические» номера граф: уровень бюджета
  и показатель определяются по тексту шапки.
* После изменений разбора: `python -m pytest`, `python -m roskazna_kbs build --force`
  (без `--force` части пакетов не пересобираются — они привязаны к SHA-256 пакета, а не к
  версии кода), `python scripts/coverage.py`, проверить разделы «Уникальность ключей»
  (должны быть нули) и «Нераспознанные графы» в `docs/coverage.md`.
* Опечатку в шапке источника исправлять правилом по её тексту (`dims.HEADER_FIXES`,
  `forms._fix_duplicate_headers`), а не номером графы.
* Для RAR нужен `unrar` или 7-Zip: `bsdtar` не читает часть архивов 2013 г.
  (`docs/maintenance.md`).

## Где что

* Конвейер и модули — [README.md](README.md).
* Источник, каталог, аномалии — [docs/sources.md](docs/sources.md).
* Содержание пакетов, имена и форматы файлов по годам — [docs/files.md](docs/files.md).
* Формы и макеты таблиц по годам — [docs/forms/](docs/forms/README.md).
* Коды территорий — [docs/territories.md](docs/territories.md).
* Схема БД, правила агрегирования — [docs/database.md](docs/database.md).
* Признаки качества и известные проблемы — [docs/data-quality.md](docs/data-quality.md);
  после исправления проблемы из списка обновите таблицу «Известные проблемы».
* Сопровождение и типовые правки — [docs/maintenance.md](docs/maintenance.md).
* Покрытие и сверки (генерируется `scripts/coverage.py`) — [docs/coverage.md](docs/coverage.md).
* Примеры запросов и графиков — [docs/queries.md](docs/queries.md), [docs/examples.ipynb](docs/examples.ipynb).

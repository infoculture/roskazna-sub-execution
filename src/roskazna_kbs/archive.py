"""Чтение ZIP-пакетов Казначейства и реестр вложенных файлов.

Особенности архивов:

* имена членов на русском записаны в CP866 без флага UTF-8 (бит 0x800), поэтому
  ``zipfile`` по умолчанию показывает их как CP437-«кракозябры»;
* пакет содержит вложенные ZIP (Excel, HTML, «по графам») — они читаются рекурсивно;
  в пакетах до 2012 г. «шахматки» упакованы в RAR (нужен ``unrar`` или ``bsdtar``);
* формат члена определяется по сигнатуре, а не по расширению: книги «по графам»
  — это XLSX с расширением ``.xls``.

Архивы **не распаковываются на диск**: распакованный архив за все годы занял бы
в несколько раз больше места, чем ZIP. Парсеры читают байты членов прямо из
архива через :func:`iter_members`. Для ручного изучения есть
:func:`extract_to_dir` (команда ``extract``).

Реестр — ``data/catalog/members.csv``.
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib
from collections.abc import Iterator
from dataclasses import asdict, dataclass, fields
from pathlib import Path, PurePosixPath

from .config import DATA_DIR, FILES_CSV, MEMBERS_CSV

log = logging.getLogger(__name__)


@dataclass
class Member:
    member_id: str          # <file_id>:<idx>[:<idx>...] — путь индексов во вложенных архивах
    file_id: str
    parent_member_id: str
    depth: int
    member_index: int
    member_path: str        # путь внутри пакета: «внутренний.zip/файл.xls»
    member_name: str        # имя файла (декодированное)
    member_name_raw: str    # имя как его отдаёт zipfile
    name_encoding: str
    extension: str
    detected_format: str
    size_bytes: int
    sha256: str
    zip_datetime: str


def decode_member_name(info: zipfile.ZipInfo) -> tuple[str, str]:
    """Возвращает (читаемое имя, использованная кодировка)."""
    if info.flag_bits & 0x800:
        return info.filename, "utf-8"
    try:
        raw = info.filename.encode("cp437")
    except UnicodeEncodeError:
        return info.filename, "unknown"
    if all(b < 0x80 for b in raw):
        return info.filename, "ascii"
    for enc in ("cp866", "cp1251"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return info.filename, "cp437"


def sniff_format(data: bytes, name: str) -> str:
    head = data[:8]
    ext = PurePosixPath(name).suffix.lower()
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        # OLE2-контейнер: XLS (BIFF5/8) или DOC.
        probe = data[: 1 << 16]
        if b"W\x00o\x00r\x00k\x00b\x00o\x00o\x00k" in probe or b"B\x00o\x00o\x00k" in probe:
            return "xls"
        if b"W\x00o\x00r\x00d\x00D\x00o\x00c" in probe or ext == ".doc":
            return "doc"
        return "xls" if ext == ".xls" else "ole2"
    if head.startswith(b"PK\x03\x04") or head.startswith(b"PK\x05\x06"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
        except zipfile.BadZipFile:
            return "zip-broken"
        if "xl/workbook.bin" in names:
            return "xlsb"  # двоичная книга Excel 2007+ («Информация об АД …», 2022 г.)
        if any(n.startswith("xl/") for n in names):
            return "xlsx"
        if any(n.startswith("word/") for n in names):
            return "docx"
        return "zip"
    if head.startswith(b"Rar!"):
        return "rar"
    if head.startswith(b"7z\xbc\xaf"):
        return "7z"
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"{\\rtf"):
        return "rtf"
    if data[:4] in (b"\x09\x08\x10\x00", b"\x09\x04\x06\x00", b"\x09\x02\x06\x00", b"\x09\x00\x04\x00"):
        return "xls"  # BIFF2–BIFF4 без OLE-контейнера
    lowered = data[:4096].lower()
    if b"<?xml" in lowered and b"urn:schemas-microsoft-com:office:spreadsheet" in data[:65536].lower():
        return "xml-spreadsheet"
    if b"<html" in lowered or b"<table" in lowered or b"<!doctype html" in lowered:
        return "html"
    if ext in (".css", ".txt", ".csv"):
        return ext.lstrip(".")
    return ext.lstrip(".") or "unknown"


def _extract_commands() -> list[list[str]]:
    """Команды распаковки RAR целиком в каталог (``{src}``, ``{dst}`` подставляются).

    unrar и 7-Zip понимают все варианты RAR; bsdtar (libarchive; в Windows — ``tar.exe``,
    в macOS — ``tar``) не поддерживает фильтры RAR3 (часть «шахматок» 2013 г.)."""
    import rarfile

    def found(*names: str) -> str | None:
        return next((p for n in names if n and (p := shutil.which(n))), None)

    cmds = []
    if (unrar := found(rarfile.UNRAR_TOOL, "unrar")):
        cmds.append([unrar, "x", "-y", "-idq", "{src}", "{dst}" + os.sep])
    program_files = [os.environ.get(k) for k in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")]
    sevenzip = found(rarfile.SEVENZIP_TOOL, "7z", "7zz",
                     *[str(Path(pf) / "7-Zip" / "7z.exe") for pf in program_files if pf])
    if sevenzip:
        cmds.append([sevenzip, "x", "-y", "-bd", "-o{dst}", "{src}"])
    system_tar = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
    for name in (rarfile.BSDTAR_TOOL, "bsdtar", "tar", str(system_tar)):
        path = shutil.which(name)
        if not path:
            continue
        try:
            out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if "bsdtar" in out or "libarchive" in out:
            cmds.append([path, "-x", "-f", "{src}", "-C", "{dst}"])
            break
    return cmds


def _rar_members(data: bytes) -> list[tuple[int, str, bytes, str]]:
    """Члены RAR-архива: (индекс, имя, содержимое, дата).

    Оглавление читает ``rarfile``, содержимое — внешний ``unrar``/``7z``/``bsdtar``. Если чтение
    через ``rarfile`` не удалось (в Windows ``tar.exe`` не находит члены по имени: имена в RAR
    записаны в CP866), архив целиком распаковывается во временный каталог первым инструментом,
    который справится, и члены читаются по именам из оглавления. Индексы членов от способа
    чтения не зависят.
    """
    import rarfile

    with rarfile.RarFile(io.BytesIO(data)) as archive:
        infos = [(idx, info) for idx, info in enumerate(archive.infolist()) if not info.is_dir()]
        dates = {idx: ("%04d-%02d-%02dT%02d:%02d:%02d" % info.date_time if info.date_time else "") for idx, info in infos}
        try:
            return [(idx, info.filename, archive.read(info), dates[idx]) for idx, info in infos]
        except (rarfile.Error, OSError) as exc:
            first_error = exc
    errors = [f"rarfile: {first_error}"]
    for cmd in _extract_commands():
        with tempfile.TemporaryDirectory(prefix="roskazna-rar-") as tmp:
            src = Path(tmp) / "archive.rar"
            src.write_bytes(data)
            out = Path(tmp) / "x"
            out.mkdir()
            args = [a.replace("{src}", str(src)).replace("{dst}", str(out)) for a in cmd]
            res = subprocess.run(args, capture_output=True, timeout=600)
            if res.returncode != 0:
                errors.append(f"{Path(cmd[0]).name}: код {res.returncode}")
                continue
            members = []
            for idx, info in infos:
                path = out / Path(*PurePosixPath(info.filename.replace("\\", "/")).parts)
                if not path.is_file():
                    break
                members.append((idx, info.filename, path.read_bytes(), dates[idx]))
            else:
                return members
            errors.append(f"{Path(cmd[0]).name}: не все члены распакованы")
    raise rarfile.Error("RAR не прочитан: " + "; ".join(errors)) from first_error


def _children(data: bytes, fmt: str) -> Iterator[tuple[int, str, str, str, bytes, str]]:
    """Члены архива: (индекс, имя, имя как в архиве, кодировка имени, содержимое, дата)."""
    if fmt == "rar":
        for idx, name, payload, dt in _rar_members(data):  # нужен внешний unrar или bsdtar
            yield idx, name, name, "rar", payload, dt
        return
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for idx, info in enumerate(archive.infolist()):
            if info.is_dir():
                continue
            name, enc = decode_member_name(info)
            try:
                payload = archive.read(info)
            except zipfile.BadZipFile as exc:
                if "File name in directory" not in str(exc):
                    raise
                payload = _read_ignoring_local_name(data, info)
            yield idx, name, info.filename, enc, payload, "%04d-%02d-%02dT%02d:%02d:%02d" % info.date_time


def _read_ignoring_local_name(data: bytes, info: zipfile.ZipInfo) -> bytes:
    """Член ZIP, у которого имя в локальном заголовке не совпадает с оглавлением.

    ``Расходы.zip`` в пакете «На 1 марта 2015»: в оглавлении имя в CP866, в локальных
    заголовках — мусор; ``zipfile`` такой член не читает. Данные берутся по смещению и
    размерам из оглавления, целостность проверяется по CRC32."""
    off = info.header_offset
    if data[off:off + 4] != b"PK\x03\x04":
        raise zipfile.BadZipFile(f"{info.filename}: нет локального заголовка")
    name_len, extra_len = struct.unpack("<HH", data[off + 26:off + 30])
    start = off + 30 + name_len + extra_len
    raw = data[start:start + info.compress_size]
    if info.compress_type == zipfile.ZIP_STORED:
        out = raw
    elif info.compress_type == zipfile.ZIP_DEFLATED:
        out = zlib.decompress(raw, -15)
    else:
        raise zipfile.BadZipFile(f"{info.filename}: метод сжатия {info.compress_type} не поддерживается")
    if zlib.crc32(out) != info.CRC:
        raise zipfile.BadZipFile(f"{info.filename}: неверная CRC")
    return out


def _walk(data: bytes, file_id: str, parent: str, prefix_ids: str, prefix_path: str, depth: int,
          container: str = "zip", errors: list[str] | None = None) -> Iterator[tuple[Member, bytes]]:
    for idx, name, raw_name, enc, payload, dt in _children(data, container):
        if True:
            fmt = sniff_format(payload, name)
            member_id = f"{file_id}:{prefix_ids}{idx}"
            member_path = f"{prefix_path}{name}"
            m = Member(
                member_id=member_id,
                file_id=file_id,
                parent_member_id=parent,
                depth=depth,
                member_index=idx,
                member_path=member_path,
                member_name=PurePosixPath(name.replace("\\", "/")).name,
                member_name_raw=raw_name,
                name_encoding=enc,
                extension=PurePosixPath(name).suffix.lower(),
                detected_format=fmt,
                size_bytes=len(payload),
                sha256=hashlib.sha256(payload).hexdigest(),
                zip_datetime=dt,
            )
            yield m, payload
            if fmt in ("zip", "rar"):
                try:
                    yield from _walk(payload, file_id, member_id, f"{prefix_ids}{idx}:", f"{member_path}/", depth + 1,
                                     fmt, errors)
                except Exception as exc:  # noqa: BLE001 — битый вложенный архив не должен ронять обход
                    log.error("bad nested archive %s: %s", member_path, exc)
                    if errors is not None:
                        # содержимое архива не прочитано — вызывающий решает, считать ли пакет разобранным
                        errors.append(f"{member_path}: {type(exc).__name__}: {exc}")


def iter_members(file_row: dict, errors: list[str] | None = None) -> Iterator[tuple[Member, bytes]]:
    """Все члены пакета (рекурсивно) с их содержимым.

    ``errors`` — список, куда записываются вложенные архивы, которые не удалось прочитать
    (например, RAR без внешнего ``unrar``): их содержимое в обход не попадает."""
    path = DATA_DIR / file_row["local_path"]
    data = path.read_bytes()
    fmt = sniff_format(data, path.name)
    if fmt not in ("zip", "rar"):
        # Пакет оказался не архивом — регистрируем файл как единственный член.
        yield Member(
            member_id=f"{file_row['file_id']}:0", file_id=file_row["file_id"], parent_member_id="",
            depth=0, member_index=0, member_path=path.name, member_name=path.name,
            member_name_raw=path.name, name_encoding="", extension=path.suffix.lower(),
            detected_format=fmt, size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
            zip_datetime="",
        ), data
        return
    # Часть пакетов — RAR с расширением .zip (KBSRF-na-01.02.2020.zip).
    yield from _walk(data, file_row["file_id"], "", "", "", 0, fmt, errors)


def read_files(path: Path = FILES_CSV) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r.get("sha256")]


def inventory_all() -> list[Member]:
    rows: list[Member] = []
    files = read_files()
    for i, f in enumerate(files, 1):
        try:
            rows.extend(m for m, _ in iter_members(f))
        except (zipfile.BadZipFile, OSError) as exc:
            log.error("cannot read %s: %s", f["local_path"], exc)
        if i % 20 == 0:
            log.info("inventory %s/%s", i, len(files))
    write_members(rows)
    return rows


def write_members(rows: list[Member], path: Path = MEMBERS_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=[f.name for f in fields(Member)])
        writer.writeheader()
        for m in rows:
            writer.writerow(asdict(m))


def read_members(path: Path = MEMBERS_CSV) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _safe_relpath(name: str) -> Path:
    parts = [p for p in PurePosixPath(name.replace("\\", "/")).parts if p not in ("", ".", "..", "/")]
    return Path(*parts) if parts else Path("unnamed")


def extract_to_dir(file_row: dict, out_dir: Path) -> int:
    """Распаковывает пакет (с вложенными архивами) для ручного изучения."""
    n = 0
    for m, payload in iter_members(file_row):
        if m.detected_format in ("zip", "rar"):
            continue
        target = out_dir / _safe_relpath(m.member_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        n += 1
    return n

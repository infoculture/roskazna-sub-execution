"""Реестр files.csv общий для Windows и macOS/Linux: пути в нём всегда через «/»."""

from roskazna_kbs import download

FILE_PATH = "storage/page-files/512/КБСРФ на 01.09.2026.zip"
LOCAL_PATH = "raw/zip/monthly/2026/КБСРФ на 01.09.2026.zip"


def test_local_path_is_posix_on_any_os(tmp_path, monkeypatch):
    data = tmp_path / "data"
    target = data / LOCAL_PATH
    target.parent.mkdir(parents=True)
    target.write_bytes(b"PK")
    card = {
        "publication_type": "monthly", "filter_year": "2026", "card_title": "на 1 сентября 2026",
        "file_path": FILE_PATH, "url": "https://roskazna.gov.ru/x.zip",
    }
    prev = dict(card, package_no="7", local_path=LOCAL_PATH, size_bytes="2", sha256="ab", zip_ok="ok")
    written = []
    monkeypatch.setattr(download, "DATA_DIR", data)
    monkeypatch.setattr(download, "RAW_ZIP_DIR", data / "raw" / "zip")
    monkeypatch.setattr(download, "read_catalog", lambda: [card])
    monkeypatch.setattr(download, "read_files_registry", lambda: {FILE_PATH: prev})
    monkeypatch.setattr(download, "write_files_registry", written.append)
    monkeypatch.setattr(download, "make_session", lambda: None)

    rows = download.download_all()  # пакет уже скачан — сеть не нужна

    assert [r["local_path"] for r in rows] == [LOCAL_PATH]
    assert rows[0]["package_no"] == 7 and rows[0]["sha256"] == "ab"
    assert written == [rows]


def test_local_name_collision_gets_hash_suffix():
    taken = {"monthly/2026/a.zip"}
    row = {"file_path": "other/a.zip", "publication_type": "monthly", "filter_year": 2026}
    rel = download.local_name(row, taken)
    assert rel.as_posix() == f"monthly/2026/a__{download.file_id_for('other/a.zip')[:6]}.zip"
    assert rel.as_posix() in taken

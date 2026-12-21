"""Регрессионные тесты исправлений по итогам ревизии данных (12.2026)."""

from datetime import date
from decimal import Decimal

from roskazna_kbs.chess import _assign_codes, content_section, generic_meta, parse_chess, split_indicator
from roskazna_kbs.dims import classify_columns, classify_measure
from roskazna_kbs.forms import parse_header, parse_workbook
from roskazna_kbs.htmlform import _rubles_with_kopecks, split_summary
from roskazna_kbs.layout import Column, detect_layout
from roskazna_kbs.territory import territory_from_member_name
from roskazna_kbs.values import as_decimal
from roskazna_kbs.workbook import Sheet, Workbook


# --- числа и единицы -----------------------------------------------------------

def test_phone_number_is_not_an_amount():
    assert as_decimal("220 94 37") is None          # телефон из строки «Исполнитель»
    assert as_decimal("10 721 211 457 016,15") == Decimal("10721211457016.15")
    assert as_decimal("1\u00a0234\u00a0567,10") == Decimal("1234567.10")


def test_both_decimal_separators():
    assert as_decimal("1.234,56") == Decimal("1234.56")
    assert as_decimal("1,234.56") == Decimal("1234.56")
    assert as_decimal("1.234.567,89") == Decimal("1234567.89")


def test_unit_in_adjacent_cell_and_in_periodicity_cell():
    sh = Sheet(name="1", index=0, hidden=False, rows=[["Единица измерения:", "тыс. руб."]])
    h = parse_header(sh)
    assert (h.unit_raw, h.unit_multiplier) == ("тыс. руб.", 1000)
    sh = Sheet(name="1", index=0, hidden=False, rows=[["Периодичность: месячная\nЕдиница измерения: тыс. руб."]])
    h = parse_header(sh)
    assert (h.periodicity, h.unit_raw, h.unit_multiplier) == ("месячная", "тыс. руб.", 1000)


def test_rubles_with_kopecks_in_thousand_report():
    header = ["Код бюджетной классификации", "Наименование показателей", "Исполнено"]
    rub = [["0001010100000000011" + str(i % 10), "Налог", f"{5104616414 + i},03"] for i in range(30)]
    thousand = [["0001010100000000011" + str(i % 10), "Налог", f"{5104616 + i}"] for i in range(30)]
    assert _rubles_with_kopecks(header, rub)
    assert not _rubles_with_kopecks(header, thousand)


# --- строки формы ---------------------------------------------------------------

def _sources_sheet() -> Sheet:
    rows = [
        [None, "ОТЧЕТ ОБ ИСПОЛНЕНИИ КОНСОЛИДИРОВАННОГО БЮДЖЕТА"],
        [None] * 6 + ["Форма по ОКУД", "0503317"],
        [None, "на 1 июня 2017 г."],
        [None, "Единица измерения: руб."],
        [None, "3. Источники финансирования дефицита бюджета"],
        [None, "Наименование показателя", "Код строки", "Код источника финансирования", None, "Утвержденные назначения"],
        [None, None, None, None, None, "консолидированный бюджет субъекта Российской Федерации"],
        [None, 1.0, 2.0, 3.0, None, 4.0],
        [None, "Источники финансирования дефицита бюджетов - всего", 500.0, "x", None, 100.0],
        [None, "в том числе:", None, None, None, 30.0],
        [None, "источники внутреннего финансирования", 520.0, None, None, None],
        [None, "из них:"],
        [None, "Государственные ценные бумаги", None, "000", "01010000000000000", 30.0],
        [None, "Изменение остатков средств", 700.0, "x", None, 70.0],
        [None, "Увеличение остатков средств бюджетов", None, "000", "01050000000000500", -10.0],
        [None, "Руководитель", None, "(подпись)"],
        [None, "Исполнитель", None, None, None, "220 94 37"],
    ]
    return Sheet(name="раздел 3", index=0, hidden=False, rows=rows)


def test_label_row_values_move_to_coded_line_and_codes_are_filled():
    rep = parse_workbook(Workbook(path=None, fmt="xls", sheets=[_sources_sheet()]))
    lines = {ln["name"]: ln for ln in rep.lines}
    merged = lines["в том числе: источники внутреннего финансирования"]
    assert merged["line_code"] == "520"
    vals = {v["line_no"]: v["value"] for v in rep.values}
    assert vals[merged["line_no"]] == Decimal("30.00")
    # код строки детализации наследуется от итоговой строки выше
    assert lines["Государственные ценные бумаги"]["line_code"] == "520"
    assert lines["Увеличение остатков средств бюджетов"]["line_code"] == "700"
    assert "line_code_filled" in rep.flags
    # подписи под таблицей — не строки отчёта (телефон «220 94 37» не сумма)
    assert "Исполнитель" not in lines and "Руководитель" not in lines


def test_duplicate_header_on_one_page_taken_from_earlier_page():
    head = [["Наименование показателя", "Код строки", "На начало года", None],
            [None, None, "бюджеты городских округов", "бюджеты муниципальных районов"],
            [1.0, 2.0, 3.0, 4.0]]
    page2 = [["Наименование показателя", "Код строки", "На начало года", None],
             [None, None, "бюджеты городских округов", "бюджеты городских округов"],
             [1.0, 2.0, 3.0, 4.0]]
    rows = ([["Баланс", None, None, "Форма по ОКУД", "0503320"], ["на 1 января 2015 г."]] + head
            + [["Основные средства", "010", 5.0, 6.0]] + page2 + [["Нематериальные активы", "020", 7.0, 8.0]])
    merged = [(3, 3, 3, 4), (7, 7, 3, 4)]
    rep = parse_workbook(Workbook(path=None, fmt="xls", sheets=[Sheet(name="1", index=0, hidden=False, rows=rows,
                                                                       merged=merged)]))
    levels = {(v["line_no"], v["graph"]): v["budget_level"] for v in rep.values}
    assert levels[(2, 4)] == "municipal_district"
    assert "header_fixed_from_page" in rep.flags


def test_continuation_without_header_keeps_last_row():
    rows = [["Наименование показателя", "Код строки", "Сумма"], [1.0, 2.0, 3.0],
            ["Строка 1", "010", 5.0], ["Строка 2", "020", 6.0],
            [1.0, 2.0, 3.0], ["Строка 3", "030", 7.0]]
    sh = Sheet(name="1", index=0, hidden=False, rows=rows)
    assert detect_layout(sh, 5, 2).header_top == 5   # над строкой номеров граф — данные, а не шапка


# --- классификация граф -----------------------------------------------------------

def test_new_header_rules():
    assert classify_measure("Неисполненные назначения / субъект Российской Федерации") == "unexecuted"
    assert classify_measure("Бюджет субъекта Российской Федерации на н.г.") == "begin_balance"

    def cols(*headers):
        return classify_columns([Column(col=i + 3, graph=i + 3, block=0, role="value", header=h)
                                 for i, h in enumerate(headers)])

    got = cols("Консолидированный бюджет субъекта Российской Федерации (ЗАТО) и бюджеты территориальных "
               "государственных внебюджетных фондов",
               "Консолидированный бюджет субъекта Российской Федерации (ЗАТО) на н.г.",
               "Бюджет субъекта Российской Федерации на н.г.",
               "Бюджет субъекта Российской Федерации (внебюджет) на н.г.",
               "Консолидированный бюджет субъекта Российской Федерации (ЗАТО) и бюджеты территориальных "
               "государственных внебюджетных фондов",
               "Бюджет субъекта Российской Федерации на конец периода")
    assert got[3] == ("begin_balance", "cons_subject_tgvf", "total")
    assert got[4] == ("begin_balance", "cons_subject", "total")
    assert got[5] == ("begin_balance", "subject", "budget")
    assert got[6] == ("begin_balance", "subject", "income_generating")
    assert got[7] == ("end_balance", "cons_subject_tgvf", "total")
    assert len(set(got.values())) == len(got)

    got = cols("Бюджет субъекта Росссисйкой Федерации / итого", "Бюджет субъекта Российской Федерации / итого")
    assert got[3][1] == "cons_subject" and got[4][1] == "subject"


# --- HTML 2005–2006: одна таблица на все разделы ------------------------------------

def test_split_summary_by_line_code_and_code_shape():
    lines = [
        {"line_code": None, "classification_code": "00010101012020000110"},
        {"line_code": None, "classification_code": "00085000000000000000"},
        {"line_code": None, "classification_code": "9600"},
        {"line_code": None, "classification_code": "7900"},
        {"line_code": None, "classification_code": "00090000000000000000"},
    ]
    split_summary(lines)
    assert [ln["section"] for ln in lines] == ["income", "income", "expense", "expense", "sources"]
    assert lines[1]["kbk_code"] == "85000000000000" and lines[0]["code_raw"] == "000 101 01012 02 0000 110"
    assert lines[2]["rzpr_code"] == "9600"
    lines = [{"line_code": "200", "classification_code": "00007090000000000222"},
             {"line_code": "520", "classification_code": "00001010000020000710"}]
    split_summary(lines)
    assert lines[0]["section"] == "expense" and lines[0]["code_raw"] == "000 0709 0000000 000 222"
    assert lines[1]["section"] == "sources" and lines[1]["code_raw"] == "000 0101 0000 02 0000 710"


# --- «шахматки» ---------------------------------------------------------------

def test_chess_column_levels_and_repeated_codes():
    rows = [["Дата выдачи"], ["Форма(ы): 428"], [None, "За май 2007 года"], [], ["Консолидированные данные"], [],
            ["Наименование источника", "0100 0000000 000 000 200 000 Общегосударственные вопросы",
             "0100 0000000 000 000 200 000 Общегосударственные вопросы"],
            [None, "Исполнено: бюджеты городских округов", "Исполнено: бюджеты муниципальных районов"],
            [None, "Ф.428 Гр.16", "Ф.428 Гр.17"],
            ["Все источники", 1.0, 2.0], ["Российская Федерация", 1.0, 2.0],
            ["1-Центральный федеральный округ", 0.5, 1.5]]
    wb = Workbook(path=None, fmt="xls", sheets=[Sheet(name="1", index=0, hidden=False, rows=rows)])
    meta = {"section": "income", "graph": 3, "report_date": "2007-06-01"}
    inds, vals = parse_chess(wb, meta)
    rf = {v["budget_level"]: v["value"] for v in vals if v["territory_code"] == "00"}
    assert rf == {"city_okrug": Decimal("1.00"), "municipal_district": Decimal("2.00")}
    assert meta["section"] == "expense"          # раздел — по коду строки 200, а не по имени книги

    base = split_indicator("200000010200000001000000")["indicator_code"]
    found = [(2, {"indicator_code": base, "name": "Не определено"}),
             (3, {"indicator_code": base, "name": "Расходы на выплаты персоналу"})]
    out = _assign_codes(found, {}, {})
    assert out[3]["indicator_code"] == base and out[2]["indicator_code"] == base + "#нд"


def test_chess_content_section_and_generic_names():
    assert content_section([{"line_code": "010"}, {"line_code": "010"}]) == "income"
    assert content_section([{"line_code": "500"}, {"line_code": "520"}, {"line_code": "010"}]) == "sources"
    rows = [[], ["Наименование", "500 *** 90000000000000000\nИсточники"], ["Российская Федерация", 1.0]] + [[]] * 8
    wb = Workbook(path=None, fmt="xlsx", sheets=[Sheet(name="1", index=0, hidden=False, rows=rows)])
    meta = generic_meta("Доходы расходы источники по графам.zip/Доходы расходы источники по графам/источники/"
                        "0503317-3_ROSKAZNA_3_29.xlsx", wb, "2017-06-01")
    assert meta == {"section": "sources", "graph": 29, "report_date": "2017-06-01"}
    meta = generic_meta("Доходы расходы источники по графам/Расходы/книга.xls", wb, "2017-06-01")
    assert meta["section"] == "expense"


def test_summary_code_9500():
    assert territory_from_member_name("0503317-3_FO_9500-184066.XLS") == "95"
    assert territory_from_member_name("0503317-3_FO_061-1517646.XLS") == "61"


def test_zip_member_with_mismatched_local_name():
    import io
    import zipfile

    from roskazna_kbs.archive import _children

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Rashody/gr14.xls", b"payload" * 100)
    data = bytearray(buf.getvalue())
    data[30:30 + len("Rashody")] = b"_\xff\xa1\xa5R\xfd\xab"   # мусор в имени локального заголовка
    members = list(_children(bytes(data), "zip"))
    assert members[0][1] == "Rashody/gr14.xls" and members[0][4] == b"payload" * 100


def test_chess_repeated_total_with_same_values_is_dropped():
    rows = [[], ["Наименование", "500 *** 90000000000000000\nИсточники финансирования - всего",
                 "500 *** 90000000000000000\nИтого источников финансирования",
                 "010 *** 85000000000000000\nДоходы бюджета - ИТОГО", "010 *** 85000000000000000\nДоходы бюджета - всего"],
            ["Российская Федерация", 5.0, 5.0, 7.0, 1.0]] + [[]] * 8
    wb = Workbook(path=None, fmt="xlsx", sheets=[Sheet(name="1", index=0, hidden=False, rows=rows)])
    inds, vals = parse_chess(wb, {"section": "sources", "graph": 14, "report_date": "2008-03-01"})
    codes = sorted(v["indicator_code"] for v in vals)
    assert codes == ["010 *** 85000000000000000", "010 *** 85000000000000000#2", "500 *** 90000000000000000"]

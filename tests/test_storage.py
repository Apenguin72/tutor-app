"""storage/ 與 core/export.py 的測試：CSV 讀寫來回一致、只讀寫自己的資料、舊格式轉換、Excel 匯出。"""
import csv
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path

import openpyxl

from core import actions
from core.export import settlement_workbook, summary_table
from core.ledger import month_settlement
from core.models import EXTRA, LEAVE
from storage.csv_repo import CsvRepository

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"
NOW = datetime(2026, 11, 30, 12, 0)


def test_sample_data_loads(tmp_path):
    repo = CsvRepository("local@example.com", tmp_path, SAMPLE)
    students, slots, events = repo.load_students(), repo.load_slots(), repo.load_events()
    assert [s.code for s in students] == ["001", "002", "003"]
    assert students[0].phone.startswith("0912")          # 電話開頭的 0 不能不見
    assert students[2].price is None
    assert slots[2].valid_to == date(2026, 11, 15)
    assert {e.kind for e in events} == {LEAVE, EXTRA}


def test_round_trip_and_owner_isolation(tmp_path):
    mine = CsvRepository("a@example.com", tmp_path)
    other = CsvRepository("b@example.com", tmp_path)
    mine.save_slots(actions.add_slot([], mine.owner, "001", 2, time(18, 0), 90, date(2026, 9, 1)))
    mine.save_events(actions.add_extra([], mine.owner, "001", date(2026, 12, 6),
                                       time(14, 0), 90, NOW, note="補課, 含逗號"))
    other.save_slots(actions.add_slot([], other.owner, "999", 0, time(9, 0), 60, date(2026, 1, 1)))

    assert [s.code for s in mine.load_slots()] == ["001"]
    assert [s.code for s in other.load_slots()] == ["999"]
    event = mine.load_events()[0]
    assert (event.kind, event.date, event.start, event.minutes, event.note) == (
        EXTRA, date(2026, 12, 6), time(14, 0), 90, "補課, 含逗號")
    assert event.created_at == NOW


def test_old_v20_events_are_converted(tmp_path):
    """v2.0 的舊 CSV（parent_leave／teacher_leave／makeup、handling 欄）讀進來會轉成新格式。"""
    columns = ["owner", "event_id", "code", "kind", "lesson_date", "slot_id", "handling",
               "date", "start", "minutes", "created_at", "note"]
    rows = [
        ["o", "e1", "001", "parent_leave", "2026-11-11", "s1", "makeup", "", "", "", "", ""],
        ["o", "e2", "001", "teacher_leave", "2026-11-18", "s1", "makeup", "", "", "", "", ""],
        ["o", "e3", "001", "makeup", "", "", "", "2026-12-06", "14:00", "90", "", ""],
    ]
    with open(tmp_path / "events.csv", "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([columns, *rows])
    kinds = [e.kind for e in CsvRepository("o", tmp_path).load_events()]
    assert kinds == [LEAVE, LEAVE, EXTRA]


def test_summary_and_excel_export(tmp_path):
    repo = CsvRepository("local@example.com", tmp_path, SAMPLE)
    rows = month_settlement(repo.load_students(), repo.load_slots(), repo.load_events(),
                            2026, 11, NOW)
    table = summary_table(rows)
    assert list(table.columns) == ["代號", "姓名", "排定", "請假", "加課", "實上", "還沒上",
                                   "單價", "應收"]
    assert table.iloc[-1]["代號"] == "合計"
    assert table.iloc[-1]["實上"] == sum(r.attended for r in rows)

    wb = openpyxl.load_workbook(BytesIO(settlement_workbook(rows)))
    assert wb.sheetnames == ["總表", "001 王小明", "002 李美華", "003 陳家豪"]
    assert wb["總表"].cell(row=len(rows) + 2, column=1).value == "合計"

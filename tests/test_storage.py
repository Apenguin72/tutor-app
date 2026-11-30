"""storage/ 與 core/export.py 的測試：CSV 讀寫來回一致、只讀寫自己的資料、Excel 匯出。"""
from datetime import date, datetime, time
from io import BytesIO
from pathlib import Path

import openpyxl

from core import actions
from core.export import ledger_workbook
from core.ledger import month_ledger
from storage.csv_repo import CsvRepository

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample"


def test_sample_data_loads(tmp_path):
    repo = CsvRepository("local@example.com", tmp_path, SAMPLE)
    students, slots, events = repo.load_students(), repo.load_slots(), repo.load_events()
    assert [s.code for s in students] == ["001", "002", "003"]
    assert students[0].phone.startswith("0912")          # 電話開頭的 0 不能不見
    assert students[2].price is None
    assert slots[2].valid_to == date(2026, 11, 15)
    assert events[2].start == time(14, 0)


def test_round_trip_and_owner_isolation(tmp_path):
    mine = CsvRepository("a@example.com", tmp_path)
    other = CsvRepository("b@example.com", tmp_path)
    now = datetime(2026, 11, 30, 12, 0)
    mine.save_slots(actions.add_slot([], mine.owner, "001", 2, time(18, 0), 90, date(2026, 9, 1)))
    mine.save_events(actions.add_makeup([], mine.owner, "001", date(2026, 12, 6),
                                        time(14, 0), 90, now, note="補課, 含逗號"))
    other.save_slots(actions.add_slot([], other.owner, "999", 0, time(9, 0), 60, date(2026, 1, 1)))

    assert [s.code for s in mine.load_slots()] == ["001"]
    assert [s.code for s in other.load_slots()] == ["999"]
    event = mine.load_events()[0]
    assert (event.date, event.start, event.minutes, event.note) == (
        date(2026, 12, 6), time(14, 0), 90, "補課, 含逗號")
    assert event.created_at == now


def test_excel_export(tmp_path):
    repo = CsvRepository("local@example.com", tmp_path, SAMPLE)
    rows = month_ledger(repo.load_students(), repo.load_slots(), repo.load_events(),
                        2026, 11, datetime(2026, 11, 30, 12, 0))
    wb = openpyxl.load_workbook(BytesIO(ledger_workbook(rows, with_amount=True)))
    assert wb.sheetnames == ["總表", "001 王小明", "002 李美華", "003 陳家豪"]
    header = [c.value for c in wb["總表"][1]]
    assert "月底待補" in header and "應收" in header

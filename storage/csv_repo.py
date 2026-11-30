"""本機 CSV 模式：三個表存在 data/ 資料夾（students.csv、slots.csv、events.csv）。

第一次執行時，如果 data/ 裡沒有檔案，會從 data/sample/ 複製虛構的範例資料。
data/*.csv 不會進 Git（見 .gitignore），範例資料在 data/sample/ 才會。
"""
from __future__ import annotations

import csv
import shutil
from pathlib import Path

from storage.base import (
    EVENT_COLUMNS, SLOT_COLUMNS, STUDENT_COLUMNS, Repository,
    event_from_row, slot_from_row, student_from_row, to_row,
)

TABLES = {"students": STUDENT_COLUMNS, "slots": SLOT_COLUMNS, "events": EVENT_COLUMNS}


class CsvRepository(Repository):
    """把資料存成本機 CSV 檔。"""

    def __init__(self, owner: str, data_dir: Path, sample_dir: Path | None = None):
        super().__init__(owner)
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        for name, columns in TABLES.items():
            path = self._path(name)
            if path.exists():
                continue
            sample = Path(sample_dir) / f"{name}.csv" if sample_dir else None
            if sample and sample.exists():
                shutil.copy(sample, path)
            else:
                self._write_rows(name, [])

    def _path(self, name: str) -> Path:
        return self.data_dir / f"{name}.csv"

    def _read_rows(self, name: str) -> list[dict]:
        """讀出整個表（所有老師的資料），每格都是文字。"""
        with open(self._path(name), encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        return [{c: (r.get(c) or "").strip() for c in TABLES[name]} for r in rows]

    def _write_rows(self, name: str, rows: list[dict]) -> None:
        # utf-8-sig：用 Excel 直接打開 CSV 時中文不會變亂碼
        with open(self._path(name), "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=TABLES[name])
            writer.writeheader()
            writer.writerows(rows)

    def _mine(self, name: str) -> list[dict]:
        return [r for r in self._read_rows(name) if r["owner"] == self.owner]

    def _replace_mine(self, name: str, objects) -> None:
        """保留其他老師的資料，只把自己的資料換成 objects。"""
        others = [r for r in self._read_rows(name) if r["owner"] != self.owner]
        mine = [to_row(o, TABLES[name]) for o in objects]
        for r in mine:
            r["owner"] = self.owner
        self._write_rows(name, others + mine)

    def load_students(self):
        return [student_from_row(r) for r in self._mine("students")]

    def load_slots(self):
        return [slot_from_row(r) for r in self._mine("slots")]

    def load_events(self):
        return [event_from_row(r) for r in self._mine("events")]

    def save_students(self, students):
        self._replace_mine("students", students)

    def save_slots(self, slots):
        self._replace_mine("slots", slots)

    def save_events(self, events):
        self._replace_mine("events", events)

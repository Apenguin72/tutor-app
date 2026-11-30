"""Repository 介面：畫面只透過它讀寫資料，不管資料存在 CSV 還是 Google 試算表。

也負責「一列文字」和 core/models 的 dataclass 之間的轉換，
兩種儲存方式共用同一套欄位與轉換規則（欄位見 SPEC.md 第 3 節）。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime, time

from core.models import Event, Slot, Student

STUDENT_COLUMNS = ["owner", "code", "name", "parent", "phone", "subject",
                   "leave_rule", "price", "price_unit"]
SLOT_COLUMNS = ["owner", "slot_id", "code", "weekday", "start", "minutes",
                "valid_from", "valid_to"]
EVENT_COLUMNS = ["owner", "event_id", "code", "kind", "lesson_date", "slot_id", "handling",
                 "date", "start", "minutes", "created_at", "note"]


# ── 文字 → Python 值（空白一律變成 None）──
def _date(text: str) -> date | None:
    return date.fromisoformat(text) if text else None


def _time(text: str) -> time | None:
    return time.fromisoformat(text) if text else None


def _int(text: str) -> int | None:
    return int(float(text)) if text else None


def _float(text: str) -> float | None:
    return float(text) if text else None


# ── Python 值 → 文字 ──
def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def student_from_row(r: dict) -> Student:
    """把一列文字轉成 Student。"""
    return Student(owner=r["owner"], code=r["code"], name=r["name"], parent=r["parent"],
                   phone=r["phone"], subject=r["subject"], leave_rule=r["leave_rule"],
                   price=_float(r["price"]), price_unit=r["price_unit"] or "lesson")


def slot_from_row(r: dict) -> Slot:
    """把一列文字轉成 Slot。"""
    return Slot(owner=r["owner"], slot_id=r["slot_id"], code=r["code"],
                weekday=int(r["weekday"]), start=_time(r["start"]), minutes=int(r["minutes"]),
                valid_from=_date(r["valid_from"]), valid_to=_date(r["valid_to"]))


def event_from_row(r: dict) -> Event:
    """把一列文字轉成 Event。"""
    return Event(owner=r["owner"], event_id=r["event_id"], code=r["code"], kind=r["kind"],
                 lesson_date=_date(r["lesson_date"]), slot_id=r["slot_id"] or None,
                 handling=r["handling"] or None, date=_date(r["date"]),
                 start=_time(r["start"]), minutes=_int(r["minutes"]),
                 created_at=datetime.fromisoformat(r["created_at"]) if r["created_at"] else None,
                 note=r["note"])


def to_row(obj, columns: list[str]) -> dict:
    """把 dataclass 轉成一列文字。"""
    return {c: _text(getattr(obj, c)) for c in columns}


class Repository(ABC):
    """資料存取介面。每個方法只處理目前這位老師（owner）的資料。"""

    def __init__(self, owner: str):
        self.owner = owner

    @abstractmethod
    def load_students(self) -> list[Student]: ...

    @abstractmethod
    def load_slots(self) -> list[Slot]: ...

    @abstractmethod
    def load_events(self) -> list[Event]: ...

    @abstractmethod
    def save_students(self, students: list[Student]) -> None:
        """用 students 取代這位老師所有的學生資料。"""

    @abstractmethod
    def save_slots(self, slots: list[Slot]) -> None:
        """用 slots 取代這位老師所有的時段資料。"""

    @abstractmethod
    def save_events(self, events: list[Event]) -> None:
        """用 events 取代這位老師所有的事件資料。"""

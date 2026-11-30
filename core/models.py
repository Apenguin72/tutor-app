"""資料模型：學生、固定時段、例外事件、課程。

這裡只定義資料長什麼樣子，不做任何計算。
欄位說明請對照 SPEC.md 第 3 節。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

# ── 事件種類（events.kind）──
LEAVE = "leave"  # 請假（不分家長或老師），指向某一堂固定課
EXTRA = "extra"  # 加課（含補課），多一堂課

# ── 課程狀態（Lesson.status）──
DONE = "done"          # 已上課：開始時間已過且沒請假，自動判定
UPCOMING = "upcoming"  # 還沒上
# 請假的狀態直接用 LEAVE

STATUS_LABELS = {DONE: "✅ 已上課", UPCOMING: "⚪ 還沒上", LEAVE: "🟠 請假"}
EXTRA_TAG = "➕ 加課"

WEEKDAY_LABELS = ("一", "二", "三", "四", "五", "六", "日")


@dataclass(frozen=True)
class Student:
    """一位學生（以及家長聯絡方式、每堂學費）。"""
    owner: str
    code: str
    name: str
    parent: str = ""
    phone: str = ""
    subject: str = ""
    price: float | None = None  # 每堂學費，空白就不算金額


@dataclass(frozen=True)
class Slot:
    """每週固定時段。valid_to 為 None 表示持續中。"""
    owner: str
    slot_id: str
    code: str
    weekday: int      # 0＝一 … 6＝日
    start: time
    minutes: int
    valid_from: date
    valid_to: date | None = None


@dataclass(frozen=True)
class Event:
    """例外事件：請假（指向某一堂固定課）或加課（自己有日期時間）。"""
    owner: str
    event_id: str
    code: str
    kind: str
    # 請假用：指向哪一堂固定課
    lesson_date: date | None = None
    slot_id: str | None = None
    # 加課用：日期、時間、時長
    date: date | None = None
    start: time | None = None
    minutes: int | None = None
    created_at: datetime | None = None
    note: str = ""  # 例如「補課」、「段考加課」


@dataclass(frozen=True)
class Lesson:
    """計算出來的一堂課（不會存檔，每次由 slots＋events 算出）。"""
    code: str
    date: date
    start: time
    minutes: int
    status: str                  # DONE／UPCOMING／LEAVE
    is_extra: bool = False       # 是不是加課
    slot_id: str | None = None   # 固定課才有
    event_id: str | None = None  # 請假或加課事件的 id
    note: str = ""

    @property
    def is_leave(self) -> bool:
        """這堂是不是請假。"""
        return self.status == LEAVE

    @property
    def end(self) -> time:
        """結束時間。"""
        total = self.start.hour * 60 + self.start.minute + self.minutes
        return time((total // 60) % 24, total % 60)

    @property
    def label(self) -> str:
        """狀態文字，加課會多一個「加課」標籤，例如「✅ 已上課　➕ 加課」。"""
        text = STATUS_LABELS[self.status]
        return f"{text}　{EXTRA_TAG}" if self.is_extra else text

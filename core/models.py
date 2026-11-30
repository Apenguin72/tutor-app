"""資料模型：學生、固定時段、例外事件、課程。

這裡只定義資料長什麼樣子，不做任何計算。
欄位說明請對照 SPEC.md 第 3 節。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

# ── 請假的處理方式（students.leave_rule 與 events.handling 共用）──
MAKEUP = "makeup"        # 要補課
NO_CHARGE = "no_charge"  # 不補也不收費
CHARGE = "charge"        # 不補但照收
HANDLINGS = (MAKEUP, NO_CHARGE, CHARGE)
HANDLING_LABELS = {MAKEUP: "要補課", NO_CHARGE: "不補也不收費", CHARGE: "不補但照收"}

# ── 計費單位 ──
PER_LESSON = "lesson"
PER_HOUR = "hour"
PRICE_UNIT_LABELS = {PER_LESSON: "每堂", PER_HOUR: "每小時"}

# ── 事件種類（events.kind）──
PARENT_LEAVE = "parent_leave"    # 家長請假
TEACHER_LEAVE = "teacher_leave"  # 老師請假
MAKEUP_LESSON = "makeup"         # 補課
LEAVE_KINDS = (PARENT_LEAVE, TEACHER_LEAVE)
KIND_LABELS = {PARENT_LEAVE: "家長請假", TEACHER_LEAVE: "老師請假", MAKEUP_LESSON: "補課"}

# ── 課程狀態（Lesson.status）──
DONE = "done"                        # 固定課，已上課（自動判斷）
UPCOMING = "upcoming"                # 固定課，還沒上
STATUS_PARENT_LEAVE = PARENT_LEAVE   # 固定課，家長請假
STATUS_TEACHER_LEAVE = TEACHER_LEAVE  # 固定課，老師請假
MAKEUP_DONE = "makeup_done"          # 補課，已上
MAKEUP_UPCOMING = "makeup_upcoming"  # 補課，還沒上

STATUS_LABELS = {
    DONE: "✅ 已上課",
    UPCOMING: "⚪ 還沒上",
    STATUS_PARENT_LEAVE: "🟠 家長請假",
    STATUS_TEACHER_LEAVE: "🟠 老師請假",
    MAKEUP_DONE: "🟢 補課（已上）",
    MAKEUP_UPCOMING: "⚪ 補課（還沒上）",
}

WEEKDAY_LABELS = ("一", "二", "三", "四", "五", "六", "日")


@dataclass(frozen=True)
class Student:
    """一位學生（以及家長聯絡方式、請假規則、單價）。"""
    owner: str
    code: str
    name: str
    parent: str = ""
    phone: str = ""
    subject: str = ""
    leave_rule: str = MAKEUP
    price: float | None = None   # 空白就不算金額
    price_unit: str = PER_LESSON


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
    """例外事件：請假（指向某一堂固定課）或補課（自己有日期時間）。"""
    owner: str
    event_id: str
    code: str
    kind: str
    # 請假用：指向哪一堂固定課
    lesson_date: date | None = None
    slot_id: str | None = None
    handling: str | None = None
    # 補課用：日期、時間、時長
    date: date | None = None
    start: time | None = None
    minutes: int | None = None
    created_at: datetime | None = None
    note: str = ""


@dataclass(frozen=True)
class Lesson:
    """計算出來的一堂課（不會存檔，每次由 slots＋events 算出）。"""
    code: str
    date: date
    start: time
    minutes: int
    status: str
    slot_id: str | None = None    # 固定課才有
    event_id: str | None = None   # 請假或補課事件的 id
    handling: str | None = None   # 請假的處理方式

    @property
    def is_makeup(self) -> bool:
        """這堂是不是補課。"""
        return self.status in (MAKEUP_DONE, MAKEUP_UPCOMING)

    @property
    def is_leave(self) -> bool:
        """這堂是不是請假。"""
        return self.status in LEAVE_KINDS

    @property
    def end(self) -> time:
        """結束時間。"""
        total = self.start.hour * 60 + self.start.minute + self.minutes
        return time((total // 60) % 24, total % 60)

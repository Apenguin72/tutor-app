"""修改資料的操作：請假、取消請假、補課、刪除補課、修改時段、刪除學生。

每個函式都接收「目前的資料」並回傳「新的資料」（不會改到傳進來的 list），
存檔由 storage/ 負責。這樣畫面和測試可以用同一套邏輯。
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta

from core.models import LEAVE_KINDS, MAKEUP_LESSON, Event, Lesson, Slot, Student
from core.schedule import leave_index


def new_id(prefix: str) -> str:
    """產生一個不會重複的 id，例如 e3f9a1c2b7d4。"""
    return prefix + uuid.uuid4().hex[:12]


def add_leave(events: list[Event], owner: str, lesson: Lesson, kind: str,
              handling: str, now: datetime, note: str = "",
              event_id: str | None = None) -> list[Event]:
    """把某一堂固定課標記為請假。同一堂已經請過假就報錯。"""
    if kind not in LEAVE_KINDS:
        raise ValueError(f"不是請假種類：{kind}")
    if lesson.slot_id is None:
        raise ValueError("只有固定課可以請假")
    if (lesson.slot_id, lesson.date) in leave_index(events):
        raise ValueError("這堂課已經請過假了")
    event = Event(
        owner=owner, event_id=event_id or new_id("e"), code=lesson.code, kind=kind,
        lesson_date=lesson.date, slot_id=lesson.slot_id, handling=handling,
        created_at=now, note=note,
    )
    return [*events, event]


def add_makeup(events: list[Event], owner: str, code: str, day: date, start: time,
               minutes: int, now: datetime, note: str = "",
               event_id: str | None = None) -> list[Event]:
    """新增一堂補課。"""
    if minutes <= 0:
        raise ValueError("時長必須大於 0")
    event = Event(
        owner=owner, event_id=event_id or new_id("e"), code=code, kind=MAKEUP_LESSON,
        date=day, start=start, minutes=minutes, created_at=now, note=note,
    )
    return [*events, event]


def remove_event(events: list[Event], event_id: str) -> list[Event]:
    """刪除一筆事件。用在「取消請假」和「刪除這堂補課」。"""
    return [e for e in events if e.event_id != event_id]


def add_slot(slots: list[Slot], owner: str, code: str, weekday: int, start: time,
             minutes: int, valid_from: date, valid_to: date | None = None,
             slot_id: str | None = None) -> list[Slot]:
    """新增一個每週固定時段。"""
    if not 0 <= weekday <= 6:
        raise ValueError("星期必須是 0（一）到 6（日）")
    if minutes <= 0:
        raise ValueError("時長必須大於 0")
    if valid_to is not None and valid_to < valid_from:
        raise ValueError("結束日不能早於開始日")
    slot = Slot(owner=owner, slot_id=slot_id or new_id("s"), code=code, weekday=weekday,
                start=start, minutes=minutes, valid_from=valid_from, valid_to=valid_to)
    return [*slots, slot]


def change_slot(slots: list[Slot], slot_id: str, weekday: int, start: time,
                minutes: int, effective: date,
                new_slot_id: str | None = None) -> list[Slot]:
    """修改上課時間（SPEC.md 3.2）：不改舊列，而是讓舊時段在生效日前一天結束，再新增一列。

    這樣生效日以前的課（和它們的請假紀錄）都不會被改到。
    """
    old = next((s for s in slots if s.slot_id == slot_id), None)
    if old is None:
        raise ValueError("找不到這個時段")
    if effective <= old.valid_from:
        raise ValueError(f"生效日必須晚於原時段的開始日（{old.valid_from}）")
    if old.valid_to is not None and effective > old.valid_to:
        raise ValueError(f"原時段在 {old.valid_to} 已經結束")
    ended = Slot(**{**old.__dict__, "valid_to": effective - timedelta(days=1)})
    result = [ended if s.slot_id == slot_id else s for s in slots]
    return add_slot(result, old.owner, old.code, weekday, start, minutes,
                    valid_from=effective, valid_to=old.valid_to, slot_id=new_slot_id)


def delete_student(students: list[Student], slots: list[Slot], events: list[Event],
                   code: str) -> tuple[list[Student], list[Slot], list[Event]]:
    """刪除學生，連同他的時段與事件一起刪除。"""
    return ([s for s in students if s.code != code],
            [s for s in slots if s.code != code],
            [e for e in events if e.code != code])

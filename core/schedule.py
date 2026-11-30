"""由固定時段與例外事件，算出某段期間的每一堂課（SPEC.md 4.1）。

全部是純函式：不讀檔、不連網路，「現在時間」由參數 now 傳入。
now 是台北當地時間的 datetime（不帶時區），now.date() 就是「今天」。
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from core.models import (
    DONE, LEAVE_KINDS, MAKEUP_DONE, MAKEUP_LESSON, MAKEUP_UPCOMING, UPCOMING,
    Event, Lesson, Slot, Student,
)


def has_started(day: date, start: time, now: datetime) -> bool:
    """這堂課是否已經開始（日期在今天以前，或今天且開始時間已到）。"""
    today = now.date()
    return day < today or (day == today and now.time() >= start)


def slot_dates(slot: Slot, start: date, end: date) -> list[date]:
    """列出某個固定時段在 start～end（含）之間的上課日期。"""
    first = max(start, slot.valid_from)
    last = end if slot.valid_to is None else min(end, slot.valid_to)
    if first > last:
        return []
    # 跳到第一個星期相符的日期（date.weekday() 也是 0＝一 … 6＝日）
    day = first + timedelta(days=(slot.weekday - first.weekday()) % 7)
    result = []
    while day <= last:
        result.append(day)
        day += timedelta(days=7)
    return result


def slot_has_lesson_on(slot: Slot, day: date) -> bool:
    """這個固定時段在 day 這天有沒有課。"""
    return bool(slot_dates(slot, day, day))


def leave_index(events: list[Event]) -> dict[tuple[str, date], Event]:
    """把請假事件整理成 {(slot_id, lesson_date): 事件}，方便查詢某堂課有沒有請假。"""
    return {
        (e.slot_id, e.lesson_date): e
        for e in events
        if e.kind in LEAVE_KINDS and e.slot_id and e.lesson_date
    }


def orphan_leaves(slots: list[Slot], events: list[Event]) -> list[Event]:
    """找出指向「已經不存在的課」的請假（例如時段被改掉後），計算時會忽略它們。"""
    by_id = {s.slot_id: s for s in slots}
    result = []
    for e in events:
        if e.kind not in LEAVE_KINDS:
            continue
        slot = by_id.get(e.slot_id)
        if slot is None or e.lesson_date is None or not slot_has_lesson_on(slot, e.lesson_date):
            result.append(e)
    return result


def lessons(students: list[Student], slots: list[Slot], events: list[Event],
            start: date, end: date, now: datetime) -> list[Lesson]:
    """回傳 start～end（含）之間的每一堂課，依日期、時間排序。

    - 固定時段展開成一堂堂的課；有請假事件的標記為請假。
    - 沒請假的課：已開始就自動算「已上課」，否則「還沒上」。
    - 每筆補課事件各自產生一堂補課。
    - 只包含 students 裡有的學生。
    """
    codes = {s.code for s in students}
    leaves = leave_index(events)
    result: list[Lesson] = []

    for slot in slots:
        if slot.code not in codes:
            continue
        for day in slot_dates(slot, start, end):
            leave = leaves.get((slot.slot_id, day))
            if leave is not None:
                status = leave.kind
            elif has_started(day, slot.start, now):
                status = DONE
            else:
                status = UPCOMING
            result.append(Lesson(
                code=slot.code, date=day, start=slot.start, minutes=slot.minutes,
                status=status, slot_id=slot.slot_id,
                event_id=leave.event_id if leave else None,
                handling=leave.handling if leave else None,
            ))

    for e in events:
        if e.kind != MAKEUP_LESSON or e.code not in codes or e.date is None:
            continue
        if not (start <= e.date <= end):
            continue
        status = MAKEUP_DONE if has_started(e.date, e.start, now) else MAKEUP_UPCOMING
        result.append(Lesson(
            code=e.code, date=e.date, start=e.start, minutes=e.minutes,
            status=status, event_id=e.event_id,
        ))

    result.sort(key=lambda x: (x.date, x.start, x.code))
    return result

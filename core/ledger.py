"""帳本與金額計算（SPEC.md 4.2）。

⚠️ 所有「計費」與「補課」規則都集中在這個檔案。
這些規則是暫定的，回訪受訪者後（docs/訪談大綱.md 第 4、5、7、8 題）可能要修改，
修改時請同步更新 SPEC.md，並跑 pytest。

目前的規則：
1. 請假的預設處理：家長請假 → 照學生的 leave_rule；老師請假 → 要補課。
2. 「實上」＝該月已上的固定課＋該月已上的補課。
3. 「月底待補」＝（處理方式為「要補課」、且課程日期在月底以前的請假數）
                 －（日期在月底以前的補課數），最小為 0。
   補課比請假多時，另外標記 over_makeup，讓畫面提示。
4. 「尚未安排」＝（所有要補課的請假數）－（所有已安排的補課數，不論是否已上），最小為 0。
   用在「＋ 補課」選學生時，提醒還有幾堂沒排。
5. 「應收」＝（實上的課＋處理方式為「照收」的請假）× 單價。
   每小時計費時，每堂依分鐘數換算成小時（90 分鐘＝1.5 小時）。單價空白就不算。
6. 指向已不存在課程的請假（例如時段改掉後）一律忽略，畫面另外警告。
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime

from core.models import (
    CHARGE, DONE, MAKEUP, MAKEUP_DONE, MAKEUP_LESSON, NO_CHARGE, PARENT_LEAVE,
    PER_HOUR, TEACHER_LEAVE, Event, Lesson, Slot, Student,
)
from core.schedule import lessons, orphan_leaves


def default_handling(kind: str, student: Student) -> str:
    """請假時預設的處理方式（規則 1）。"""
    if kind == PARENT_LEAVE:
        return student.leave_rule
    return MAKEUP  # 老師請假預設要補課


def month_range(year: int, month: int) -> tuple[date, date]:
    """某月份的第一天與最後一天。"""
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def _valid_makeup_leaves(code: str, slots: list[Slot], events: list[Event]) -> list[Event]:
    """某學生「要補課」的請假（排除指向不存在課程的請假）。"""
    orphan_ids = {e.event_id for e in orphan_leaves(slots, events)}
    return [
        e for e in events
        if e.code == code and e.kind in (PARENT_LEAVE, TEACHER_LEAVE)
        and e.handling == MAKEUP and e.event_id not in orphan_ids
    ]


def _makeups(code: str, events: list[Event]) -> list[Event]:
    """某學生的所有補課事件。"""
    return [e for e in events if e.code == code and e.kind == MAKEUP_LESSON]


def owed_balance(code: str, slots: list[Slot], events: list[Event], until: date) -> int:
    """到 until（含）為止「要補課的請假數－補課數」，可能是負數（補課比較多）。（規則 3）"""
    leaves = sum(1 for e in _valid_makeup_leaves(code, slots, events) if e.lesson_date <= until)
    makeups = sum(1 for e in _makeups(code, events) if e.date <= until)
    return leaves - makeups


def unscheduled_owed(code: str, slots: list[Slot], events: list[Event]) -> int:
    """還沒安排補課的堂數＝所有要補課的請假－所有已安排的補課，最小為 0。（規則 4）"""
    n = len(_valid_makeup_leaves(code, slots, events)) - len(_makeups(code, events))
    return max(n, 0)


def lesson_fee(lesson: Lesson, student: Student) -> float:
    """一堂課的金額（規則 5）。單價空白回傳 0。"""
    if student.price is None:
        return 0.0
    if student.price_unit == PER_HOUR:
        return student.price * lesson.minutes / 60
    return student.price


def is_billable(lesson: Lesson) -> bool:
    """這堂課要不要收費：已上的課（含補課），或處理方式為「照收」的請假。（規則 5）"""
    if lesson.status in (DONE, MAKEUP_DONE):
        return True
    return lesson.is_leave and lesson.handling == CHARGE


@dataclass
class LedgerRow:
    """帳本的一列（某學生、某月份）。"""
    code: str
    name: str
    scheduled: int = 0           # 排定：該月由固定時段展開的堂數（含請假的課）
    attended: int = 0            # 實上：已上的固定課＋已上的補課
    parent_leave: int = 0        # 家長請假（總數）
    parent_leave_makeup: int = 0     # 其中：要補課
    parent_leave_no_charge: int = 0  # 其中：不補也不收費
    parent_leave_charge: int = 0     # 其中：不補但照收
    teacher_leave: int = 0       # 老師請假
    makeups: int = 0             # 補課：該月的補課堂數（含還沒上的）
    owed: int = 0                # 月底待補（最小為 0）
    over_makeup: int = 0         # 補課比請假多幾堂（0＝沒有）
    amount: float | None = None  # 應收（單價空白為 None）
    lessons: list[Lesson] = field(default_factory=list)  # 該月每一堂的明細


def student_ledger(student: Student, slots: list[Slot], events: list[Event],
                   year: int, month: int, now: datetime) -> LedgerRow:
    """計算某位學生某個月的帳本。"""
    start, end = month_range(year, month)
    month_lessons = [x for x in lessons([student], slots, events, start, end, now)
                     if x.code == student.code]
    row = LedgerRow(code=student.code, name=student.name, lessons=month_lessons)

    for x in month_lessons:
        if x.is_makeup:
            row.makeups += 1
        else:
            row.scheduled += 1
        if x.status in (DONE, MAKEUP_DONE):
            row.attended += 1
        if x.status == PARENT_LEAVE:
            row.parent_leave += 1
            if x.handling == MAKEUP:
                row.parent_leave_makeup += 1
            elif x.handling == NO_CHARGE:
                row.parent_leave_no_charge += 1
            elif x.handling == CHARGE:
                row.parent_leave_charge += 1
        if x.status == TEACHER_LEAVE:
            row.teacher_leave += 1

    balance = owed_balance(student.code, slots, events, end)
    row.owed = max(balance, 0)
    row.over_makeup = max(-balance, 0)

    if student.price is not None:
        row.amount = sum(lesson_fee(x, student) for x in month_lessons if is_billable(x))
    return row


def month_ledger(students: list[Student], slots: list[Slot], events: list[Event],
                 year: int, month: int, now: datetime) -> list[LedgerRow]:
    """所有學生某個月的帳本，依學生代號排序。"""
    return [student_ledger(s, slots, events, year, month, now)
            for s in sorted(students, key=lambda s: s.code)]

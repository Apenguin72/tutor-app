"""月結算與金額計算（SPEC.md 4.2）。

⚠️ 所有計費規則都集中在這個檔案。依回訪結果（docs/訪談紀錄.md 第 2 次訪談）：
學費按堂數計算、補課由家長和老師自行安排，不追蹤待補。

目前的規則：
1. 「實上」＝該月狀態為「已上課」的課，固定課和加課都算。
2. 請假一律不計費（不分家長或老師請假）。
3. 加課（含補課）算在它「所在的月份」，上完就計入實上與應收，照每堂單價收費。
   理由：請假的那一堂已經不收費（規則 2），之後補課再收一次，
   合起來剛好等於收一堂，不會重複收費。
   待確認：是否有「補課不收費」的情況，留到第三次訪談再問受訪者。
   如果有，再把加課分成「加課」與「補課」，並修改 lesson_fee()。
4. 「應收」＝實上 × 每堂單價。單價空白的學生只算堂數，不算金額。
5. 合計列：各欄堂數相加；應收只加有單價的學生。
6. 指向已不存在課程的請假（例如時段改掉後）一律忽略，畫面另外警告。

之後依使用者驗證的回饋修改時，請同步更新 SPEC.md，並跑 pytest。
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime

from core.models import DONE, LEAVE, UPCOMING, Event, Lesson, Slot, Student
from core.schedule import lessons


def month_range(year: int, month: int) -> tuple[date, date]:
    """某月份的第一天與最後一天。"""
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


def lesson_fee(lesson: Lesson, student: Student) -> float:
    """一堂課要收多少錢（規則 1、2、4）：已上課才收，請假和還沒上都是 0。"""
    if lesson.status != DONE or student.price is None:
        return 0.0
    return student.price


@dataclass
class MonthRow:
    """月結算的一列（某學生、某月份）。"""
    code: str
    name: str
    scheduled: int = 0           # 排定：該月由固定時段展開的堂數（含請假的）
    leave: int = 0               # 請假
    extra: int = 0               # 加課（已上＋還沒上）
    attended: int = 0            # 實上：已上課的固定課＋加課
    upcoming: int = 0            # 還沒上（月中查看時才會有）
    price: float | None = None   # 每堂單價
    amount: float | None = None  # 應收（單價空白為 None）
    lessons: list[Lesson] = field(default_factory=list)  # 該月每一堂的明細


@dataclass
class TotalRow:
    """月結算最後的合計列（規則 5）。"""
    scheduled: int = 0
    leave: int = 0
    extra: int = 0
    attended: int = 0
    upcoming: int = 0
    amount: float | None = None  # 沒有任何學生有單價時為 None


def student_month(student: Student, slots: list[Slot], events: list[Event],
                  year: int, month: int, now: datetime) -> MonthRow:
    """計算某位學生某個月的結算。"""
    start, end = month_range(year, month)
    month_lessons = lessons([student], slots, events, start, end, now)
    row = MonthRow(code=student.code, name=student.name, price=student.price,
                   lessons=month_lessons)
    for x in month_lessons:
        if x.is_extra:
            row.extra += 1
        else:
            row.scheduled += 1
        if x.status == LEAVE:
            row.leave += 1
        elif x.status == DONE:
            row.attended += 1
        elif x.status == UPCOMING:
            row.upcoming += 1
    if student.price is not None:
        row.amount = sum(lesson_fee(x, student) for x in month_lessons)
    return row


def month_settlement(students: list[Student], slots: list[Slot], events: list[Event],
                     year: int, month: int, now: datetime) -> list[MonthRow]:
    """所有學生某個月的結算，依學生代號排序。"""
    return [student_month(s, slots, events, year, month, now)
            for s in sorted(students, key=lambda s: s.code)]


def total_row(rows: list[MonthRow]) -> TotalRow:
    """把每位學生的結算加總成合計列。"""
    total = TotalRow(
        scheduled=sum(r.scheduled for r in rows),
        leave=sum(r.leave for r in rows),
        extra=sum(r.extra for r in rows),
        attended=sum(r.attended for r in rows),
        upcoming=sum(r.upcoming for r in rows),
    )
    amounts = [r.amount for r in rows if r.amount is not None]
    total.amount = sum(amounts) if amounts else None
    return total

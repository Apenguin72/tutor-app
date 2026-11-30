"""core/ 的測試：對應 SPEC.md 4.3 的必測情境，以及補充需求 A（刪除補課）、B（尚未安排）。

日曆參考：2026 年 11 月有 4 個星期三（4、11、18、25），12 月有 5 個（2、9、16、23、30）。
"""
from datetime import date, datetime, time

import pytest

from core import actions
from core.ledger import (
    default_handling, month_ledger, student_ledger, unscheduled_owed,
)
from core.models import (
    CHARGE, DONE, MAKEUP, MAKEUP_DONE, MAKEUP_UPCOMING, NO_CHARGE, PARENT_LEAVE,
    PER_HOUR, TEACHER_LEAVE, UPCOMING, Slot, Student,
)
from core.schedule import lessons, orphan_leaves

OWNER = "teacher@example.com"
WED = 2


def make_student(code="001", leave_rule=MAKEUP, price=None, unit="lesson"):
    return Student(owner=OWNER, code=code, name="測試學生", leave_rule=leave_rule,
                   price=price, price_unit=unit)


def wed_slot(code="001", start=time(18, 0), minutes=90, valid_from=date(2026, 9, 1),
             valid_to=None, slot_id="s1"):
    return Slot(owner=OWNER, slot_id=slot_id, code=code, weekday=WED, start=start,
                minutes=minutes, valid_from=valid_from, valid_to=valid_to)


def lesson_on(students, slots, events, day, now):
    """取出某天的那一堂固定課。"""
    found = [x for x in lessons(students, slots, events, day, day, now) if not x.is_makeup]
    assert len(found) == 1
    return found[0]


AFTER_ALL = datetime(2027, 1, 31, 12, 0)  # 所有測試日期都已經過去的「現在」


# 1. 固定時段正確展開成一個月的課（含 5 個星期三的月份）
def test_expand_month_with_five_wednesdays():
    s = make_student()
    dec = lessons([s], [wed_slot()], [], date(2026, 12, 1), date(2026, 12, 31), AFTER_ALL)
    assert [x.date.day for x in dec] == [2, 9, 16, 23, 30]
    nov = lessons([s], [wed_slot()], [], date(2026, 11, 1), date(2026, 11, 30), AFTER_ALL)
    assert [x.date.day for x in nov] == [4, 11, 18, 25]
    assert student_ledger(s, [wed_slot()], [], 2026, 12, AFTER_ALL).scheduled == 5


# 2. 過去的課自動算已上；今天的課在開始時間前算「還沒上」
def test_past_done_today_before_start_upcoming():
    s = make_student()
    now = datetime(2026, 11, 25, 17, 59)  # 星期三，課是 18:00
    result = lessons([s], [wed_slot()], [], date(2026, 11, 18), date(2026, 12, 2), now)
    assert [(x.date.day, x.status) for x in result] == [
        (18, DONE), (25, UPCOMING), (2, UPCOMING)]
    at_start = datetime(2026, 11, 25, 18, 0)
    assert lesson_on([s], [wed_slot()], [], date(2026, 11, 25), at_start).status == DONE


# 3. 家長請假三種 handling 的堂數與金額
def test_parent_leave_three_handlings():
    s = make_student(price=800)
    slots = [wed_slot()]
    now = datetime(2026, 12, 1, 9, 0)
    events = []
    for day, handling in [(4, MAKEUP), (11, NO_CHARGE), (18, CHARGE)]:
        x = lesson_on([s], slots, events, date(2026, 11, day), now)
        events = actions.add_leave(events, OWNER, x, PARENT_LEAVE, handling, now)
    row = student_ledger(s, slots, events, 2026, 11, now)
    assert row.scheduled == 4
    assert row.parent_leave == 3
    assert (row.parent_leave_makeup, row.parent_leave_no_charge, row.parent_leave_charge) == (1, 1, 1)
    assert row.attended == 1          # 只有 11/25 上課
    assert row.owed == 1              # 要補課的那堂
    assert row.amount == 800 * 2      # 實上 1 堂＋照收 1 堂


# 4. 老師請假預設要補課
def test_teacher_leave_defaults_to_makeup():
    s = make_student(leave_rule=NO_CHARGE)
    assert default_handling(TEACHER_LEAVE, s) == MAKEUP
    assert default_handling(PARENT_LEAVE, s) == NO_CHARGE
    now = datetime(2026, 12, 1, 9, 0)
    x = lesson_on([s], [wed_slot()], [], date(2026, 11, 11), now)
    events = actions.add_leave([], OWNER, x, TEACHER_LEAVE, default_handling(TEACHER_LEAVE, s), now)
    row = student_ledger(s, [wed_slot()], events, 2026, 11, now)
    assert row.teacher_leave == 1
    assert row.owed == 1


# 5. 11 月請假、12 月補課：11 月待補 1，12 月待補 0；補課那堂算在 12 月實上
def test_leave_in_november_makeup_in_december():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 11), now)
    events = actions.add_leave([], OWNER, x, PARENT_LEAVE, MAKEUP, now)
    events = actions.add_makeup(events, OWNER, "001", date(2026, 12, 5), time(10, 0), 90, now)

    nov = student_ledger(s, slots, events, 2026, 11, AFTER_ALL)
    dec = student_ledger(s, slots, events, 2026, 12, AFTER_ALL)
    assert nov.owed == 1 and nov.makeups == 0 and nov.attended == 3
    assert dec.owed == 0 and dec.makeups == 1
    assert dec.attended == 5 + 1      # 5 堂固定課＋1 堂補課


# 6. 補課比請假多：待補顯示 0 並提示
def test_more_makeups_than_leaves():
    s = make_student()
    now = datetime(2026, 11, 1, 9, 0)
    events = actions.add_makeup([], OWNER, "001", date(2026, 11, 7), time(10, 0), 90, now)
    row = student_ledger(s, [wed_slot()], events, 2026, 11, AFTER_ALL)
    assert row.owed == 0
    assert row.over_makeup == 1
    assert unscheduled_owed("001", [wed_slot()], events) == 0


# 7. 月中開始上課（valid_from 在月中）
def test_valid_from_mid_month():
    s = make_student()
    slot = wed_slot(valid_from=date(2026, 11, 12))
    row = student_ledger(s, [slot], [], 2026, 11, AFTER_ALL)
    assert [x.date.day for x in row.lessons] == [18, 25]
    assert row.scheduled == 2


# 8. 改上課時間後，舊紀錄不變
def test_change_slot_keeps_old_records():
    s = make_student(price=1000)
    slots = [wed_slot()]
    now = datetime(2026, 11, 12, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 4), now)
    events = actions.add_leave([], OWNER, x, PARENT_LEAVE, CHARGE, now)
    before = student_ledger(s, slots, events, 2026, 11, AFTER_ALL)

    # 從 11/16 起改成星期五 19:00、60 分鐘
    slots = actions.change_slot(slots, "s1", weekday=4, start=time(19, 0), minutes=60,
                                effective=date(2026, 11, 16), new_slot_id="s2")
    old, new = slots
    assert old.valid_to == date(2026, 11, 15) and old.weekday == WED
    assert new.valid_from == date(2026, 11, 16) and new.weekday == 4

    after = lessons([s], slots, events, date(2026, 11, 1), date(2026, 11, 30), AFTER_ALL)
    assert [(x.date.day, x.status) for x in after] == [
        (4, PARENT_LEAVE), (11, DONE), (20, DONE), (27, DONE)]
    # 11/4、11/11 那兩堂跟改之前一模一樣
    assert after[:2] == before.lessons[:2]
    assert orphan_leaves(slots, events) == []


# 8b. 改時段後，指向已不存在課程的請假會被找出來，並且不算進待補
def test_orphan_leave_is_ignored():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 1, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 25), now)
    events = actions.add_leave([], OWNER, x, PARENT_LEAVE, MAKEUP, now)
    slots = actions.change_slot(slots, "s1", weekday=4, start=time(19, 0), minutes=60,
                                effective=date(2026, 11, 16))
    assert [e.event_id for e in orphan_leaves(slots, events)] == [events[0].event_id]
    assert student_ledger(s, slots, events, 2026, 11, AFTER_ALL).owed == 0


# 9. 每小時計費、一堂 90 分鐘：應收＝1.5 × 單價
def test_hourly_price():
    s = make_student(price=600, unit=PER_HOUR)
    slot = wed_slot(valid_from=date(2026, 11, 25), valid_to=date(2026, 11, 25))
    row = student_ledger(s, [slot], [], 2026, 11, AFTER_ALL)
    assert row.attended == 1
    assert row.amount == pytest.approx(1.5 * 600)


def test_no_price_no_amount():
    assert student_ledger(make_student(), [wed_slot()], [], 2026, 11, AFTER_ALL).amount is None


# 10. 取消請假後恢復為已上或還沒上
def test_cancel_leave_restores_status():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    past = lesson_on([s], slots, [], date(2026, 11, 18), now)
    future = lesson_on([s], slots, [], date(2026, 11, 25), now)
    events = actions.add_leave([], OWNER, past, PARENT_LEAVE, MAKEUP, now)
    events = actions.add_leave(events, OWNER, future, TEACHER_LEAVE, MAKEUP, now)
    assert lesson_on([s], slots, events, date(2026, 11, 18), now).status == PARENT_LEAVE

    for e in list(events):
        events = actions.remove_event(events, e.event_id)
    assert lesson_on([s], slots, events, date(2026, 11, 18), now).status == DONE
    assert lesson_on([s], slots, events, date(2026, 11, 25), now).status == UPCOMING


# A. 刪除一堂補課後，待補自動加回來
def test_delete_makeup_restores_owed():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 11), now)
    events = actions.add_leave([], OWNER, x, PARENT_LEAVE, MAKEUP, now)
    events = actions.add_makeup(events, OWNER, "001", date(2026, 11, 21), time(10, 0), 90, now)
    assert student_ledger(s, slots, events, 2026, 11, AFTER_ALL).owed == 0
    assert unscheduled_owed("001", slots, events) == 0

    makeup_id = events[-1].event_id
    events = actions.remove_event(events, makeup_id)
    row = student_ledger(s, slots, events, 2026, 11, AFTER_ALL)
    assert row.owed == 1
    assert row.makeups == 0
    assert unscheduled_owed("001", slots, events) == 1


# B. 「尚未安排」把還沒上的補課也算成已安排；「月底待補」只算到月底
def test_unscheduled_vs_month_end_owed():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    events = []
    for day in (4, 11):
        x = lesson_on([s], slots, events, date(2026, 11, day), now)
        events = actions.add_leave(events, OWNER, x, PARENT_LEAVE, MAKEUP, now)
    events = actions.add_makeup(events, OWNER, "001", date(2026, 12, 5), time(10, 0), 90, now)

    assert unscheduled_owed("001", slots, events) == 1  # 2 堂要補，已排 1 堂
    nov = student_ledger(s, slots, events, 2026, 11, now)
    assert nov.owed == 2                                # 補課在 12 月，11 月底還欠 2 堂
    dec = [x for x in lessons([s], slots, events, date(2026, 12, 5), date(2026, 12, 5), now)]
    assert dec[0].status == MAKEUP_UPCOMING
    later = lessons([s], slots, events, date(2026, 12, 5), date(2026, 12, 5),
                    datetime(2026, 12, 5, 11, 0))
    assert later[0].status == MAKEUP_DONE


def test_cannot_leave_same_lesson_twice():
    s = make_student()
    now = datetime(2026, 11, 1, 9, 0)
    x = lesson_on([s], [wed_slot()], [], date(2026, 11, 4), now)
    events = actions.add_leave([], OWNER, x, PARENT_LEAVE, MAKEUP, now)
    with pytest.raises(ValueError):
        actions.add_leave(events, OWNER, x, TEACHER_LEAVE, MAKEUP, now)


def test_delete_student_cascades():
    s1, s2 = make_student("001"), make_student("002")
    slots = [wed_slot("001", slot_id="a"), wed_slot("002", slot_id="b")]
    now = datetime(2026, 11, 1, 9, 0)
    events = actions.add_makeup([], OWNER, "001", date(2026, 11, 7), time(10, 0), 60, now)
    students, slots, events = actions.delete_student([s1, s2], slots, events, "001")
    assert [s.code for s in students] == ["002"]
    assert [s.code for s in slots] == ["002"]
    assert events == []
    assert [r.code for r in month_ledger(students, slots, events, 2026, 11, now)] == ["002"]

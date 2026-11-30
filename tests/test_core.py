"""core/ 的測試：對應 SPEC.md 4.3 的 10 個必測情境（v2.1 按堂月結算）。

日曆參考：2026 年 11 月有 4 個星期三（4、11、18、25），12 月有 5 個（2、9、16、23、30）。
"""
from datetime import date, datetime, time

import pytest

from core import actions
from core.ledger import month_settlement, student_month, total_row
from core.models import DONE, LEAVE, UPCOMING, Slot, Student
from core.schedule import lessons, orphan_leaves

OWNER = "teacher@example.com"
WED = 2
AFTER_ALL = datetime(2027, 1, 31, 12, 0)  # 所有測試日期都已經過去的「現在」


def make_student(code="001", price=800):
    return Student(owner=OWNER, code=code, name=f"學生{code}", price=price)


def wed_slot(code="001", start=time(18, 0), minutes=90, valid_from=date(2026, 9, 1),
             valid_to=None, slot_id="s1"):
    return Slot(owner=OWNER, slot_id=slot_id, code=code, weekday=WED, start=start,
                minutes=minutes, valid_from=valid_from, valid_to=valid_to)


def lesson_on(students, slots, events, day, now):
    """取出某天的那一堂固定課。"""
    found = [x for x in lessons(students, slots, events, day, day, now) if not x.is_extra]
    assert len(found) == 1
    return found[0]


# 1. 固定時段正確展開成一個月的課（含有 5 個星期三的月份）
def test_expand_month_with_five_wednesdays():
    s = make_student()
    dec = lessons([s], [wed_slot()], [], date(2026, 12, 1), date(2026, 12, 31), AFTER_ALL)
    assert [x.date.day for x in dec] == [2, 9, 16, 23, 30]
    nov = lessons([s], [wed_slot()], [], date(2026, 11, 1), date(2026, 11, 30), AFTER_ALL)
    assert [x.date.day for x in nov] == [4, 11, 18, 25]
    row = student_month(s, [wed_slot()], [], 2026, 12, AFTER_ALL)
    assert (row.scheduled, row.attended, row.amount) == (5, 5, 5 * 800)


# 2. 過去的課自動算已上；今天的課在開始時間前算「還沒上」
def test_past_done_today_before_start_upcoming():
    s = make_student()
    now = datetime(2026, 11, 25, 17, 59)  # 星期三，課是 18:00
    result = lessons([s], [wed_slot()], [], date(2026, 11, 18), date(2026, 12, 2), now)
    assert [(x.date.day, x.status) for x in result] == [
        (18, DONE), (25, UPCOMING), (2, UPCOMING)]
    at_start = datetime(2026, 11, 25, 18, 0)
    assert lesson_on([s], [wed_slot()], [], date(2026, 11, 25), at_start).status == DONE


# 3. 請假不計入實上，也不計費；取消請假後恢復
def test_leave_not_counted_and_cancel_restores():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 11), now)
    events = actions.add_leave([], OWNER, x, now)
    row = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert (row.scheduled, row.leave, row.attended, row.amount) == (4, 1, 3, 3 * 800)
    assert lesson_on([s], slots, events, date(2026, 11, 11), now).status == LEAVE

    events = actions.remove_event(events, events[0].event_id)
    row = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert (row.leave, row.attended, row.amount) == (0, 4, 4 * 800)
    assert lesson_on([s], slots, events, date(2026, 11, 11), now).status == DONE


# 4. 加課計入它所在月份的實上與應收；刪除加課後扣回
def test_extra_counted_and_delete_removes():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 1, 9, 0)
    events = actions.add_extra([], OWNER, "001", date(2026, 11, 7), time(10, 0), 90, now,
                               note="段考加課")
    row = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert (row.scheduled, row.extra, row.attended, row.amount) == (4, 1, 5, 5 * 800)
    extra = [x for x in row.lessons if x.is_extra][0]
    assert extra.note == "段考加課" and extra.status == DONE

    events = actions.remove_event(events, events[0].event_id)
    row = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert (row.extra, row.attended, row.amount) == (0, 4, 4 * 800)


# 5. 11 月請假、12 月加課補上：11 月少一堂，12 月多一堂
def test_leave_in_november_extra_in_december():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 20, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 11), now)
    events = actions.add_leave([], OWNER, x, now)
    events = actions.add_extra(events, OWNER, "001", date(2026, 12, 5), time(10, 0), 90, now,
                               note="補課")
    nov = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    dec = student_month(s, slots, events, 2026, 12, AFTER_ALL)
    assert (nov.scheduled, nov.leave, nov.extra, nov.attended) == (4, 1, 0, 3)
    assert (dec.scheduled, dec.leave, dec.extra, dec.attended) == (5, 0, 1, 6)
    assert nov.amount == 3 * 800 and dec.amount == 6 * 800


# 6. 月中開始上課（valid_from 在月中）
def test_valid_from_mid_month():
    s = make_student()
    slot = wed_slot(valid_from=date(2026, 11, 12))
    row = student_month(s, [slot], [], 2026, 11, AFTER_ALL)
    assert [x.date.day for x in row.lessons] == [18, 25]
    assert (row.scheduled, row.attended) == (2, 2)


# 7. 改上課時間後，舊紀錄不變
def test_change_slot_keeps_old_records():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 12, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 4), now)
    events = actions.add_leave([], OWNER, x, now)
    before = student_month(s, slots, events, 2026, 11, AFTER_ALL)

    # 從 11/16 起改成星期五 19:00、60 分鐘
    slots = actions.change_slot(slots, "s1", weekday=4, start=time(19, 0), minutes=60,
                                effective=date(2026, 11, 16), new_slot_id="s2")
    old, new = slots
    assert old.valid_to == date(2026, 11, 15) and old.weekday == WED
    assert new.valid_from == date(2026, 11, 16) and new.weekday == 4

    after = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert [(x.date.day, x.status) for x in after.lessons] == [
        (4, LEAVE), (11, DONE), (20, DONE), (27, DONE)]
    assert after.lessons[:2] == before.lessons[:2]  # 11/4、11/11 跟改之前一模一樣
    assert orphan_leaves(slots, events) == []


# 8. 單價空白的學生：堂數照算，不顯示金額，合計金額不受影響
def test_blank_price():
    priced, free = make_student("001", price=800), make_student("002", price=None)
    slots = [wed_slot("001", slot_id="a"), wed_slot("002", slot_id="b")]
    rows = month_settlement([priced, free], slots, [], 2026, 11, AFTER_ALL)
    assert [(r.code, r.attended, r.amount) for r in rows] == [
        ("001", 4, 4 * 800), ("002", 4, None)]
    total = total_row(rows)
    assert (total.scheduled, total.attended, total.amount) == (8, 8, 4 * 800)
    assert total_row(month_settlement([free], slots, [], 2026, 11, AFTER_ALL)).amount is None


# 9. 月中查看：已上與還沒上分開，應收只算已上
def test_mid_month_view():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 15, 9, 0)
    events = actions.add_extra([], OWNER, "001", date(2026, 11, 28), time(10, 0), 90, now)
    row = student_month(s, slots, events, 2026, 11, now)
    assert (row.scheduled, row.extra, row.attended, row.upcoming) == (4, 1, 2, 3)
    assert row.amount == 2 * 800
    total = total_row([row])
    assert (total.attended, total.upcoming, total.amount) == (2, 3, 2 * 800)


# 10. 請假指向已不存在的課：計算時忽略（月結算頁會顯示警告）
def test_orphan_leave_is_ignored():
    s = make_student()
    slots = [wed_slot()]
    now = datetime(2026, 11, 1, 9, 0)
    x = lesson_on([s], slots, [], date(2026, 11, 25), now)
    events = actions.add_leave([], OWNER, x, now)
    slots = actions.change_slot(slots, "s1", weekday=4, start=time(19, 0), minutes=60,
                                effective=date(2026, 11, 16))
    assert [e.event_id for e in orphan_leaves(slots, events)] == [events[0].event_id]
    row = student_month(s, slots, events, 2026, 11, AFTER_ALL)
    assert row.leave == 0
    assert row.attended == 4  # 11/4、11/11 星期三＋11/20、11/27 星期五


# ── 其他：操作的防呆 ──
def test_cannot_leave_twice_or_leave_extra():
    s = make_student()
    now = datetime(2026, 11, 1, 9, 0)
    x = lesson_on([s], [wed_slot()], [], date(2026, 11, 4), now)
    events = actions.add_leave([], OWNER, x, now)
    with pytest.raises(ValueError):
        actions.add_leave(events, OWNER, x, now)
    events = actions.add_extra(events, OWNER, "001", date(2026, 11, 7), time(10, 0), 60, now)
    extra = [y for y in lessons([s], [wed_slot()], events, date(2026, 11, 7),
                                date(2026, 11, 7), now)][0]
    with pytest.raises(ValueError):
        actions.add_leave(events, OWNER, extra, now)


def test_delete_student_cascades():
    s1, s2 = make_student("001"), make_student("002")
    slots = [wed_slot("001", slot_id="a"), wed_slot("002", slot_id="b")]
    now = datetime(2026, 11, 1, 9, 0)
    events = actions.add_extra([], OWNER, "001", date(2026, 11, 7), time(10, 0), 60, now)
    students, slots, events = actions.delete_student([s1, s2], slots, events, "001")
    assert [s.code for s in students] == ["002"]
    assert [s.code for s in slots] == ["002"]
    assert events == []

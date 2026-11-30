"""① 本週（預設頁）：列出這一週每一堂課，點一下就能請假、取消請假、刪除加課。

設計原則：照常上課的課完全不用點（過了開始時間自動算已上課）。
目前開著哪個視窗記在 st.session_state["dialog"]，關掉視窗或完成操作時清除。
"""
from datetime import timedelta

import streamlit as st

from core import actions
from core.schedule import lessons
from pages_.common import (
    DEFAULT_START, close_dialog, current_slot, get_repo, lesson_label, load_all,
    md_day, now_taipei, open_dialog, phone_link,
)

repo = get_repo()
students, slots, events = load_all(repo)
by_code = {s.code: s for s in students}
now = now_taipei()
today = now.date()


def lesson_key(x) -> str:
    """一堂課的識別碼：固定課用「時段＋日期」，加課用事件 id。"""
    return x.event_id if x.is_extra else f"{x.slot_id}_{x.date}"


def save_events_and_close(new_events):
    """存檔、關閉視窗、重新整理畫面。"""
    repo.save_events(new_events)
    close_dialog()
    st.rerun()


@st.dialog("這堂課", on_dismiss=close_dialog)
def lesson_dialog(lesson):
    """點一堂課後跳出的視窗。"""
    student = by_code.get(lesson.code)
    st.markdown(f"**{lesson_label(lesson, student)}**")
    if student:
        st.markdown(f"家長：{student.parent or '（未填）'}　📞 {phone_link(student.phone)}")
    if lesson.note:
        st.caption(f"備註：{lesson.note}")

    if lesson.is_extra:
        if st.button("刪除這堂加課", type="primary", width="stretch"):
            save_events_and_close(actions.remove_event(events, lesson.event_id))
    elif lesson.is_leave:
        if st.button("取消請假", type="primary", width="stretch"):
            save_events_and_close(actions.remove_event(events, lesson.event_id))
    else:
        if st.button("請假", type="primary", width="stretch"):
            save_events_and_close(actions.add_leave(events, repo.owner, lesson, now_taipei()))


@st.dialog("＋ 加課", on_dismiss=close_dialog)
def extra_dialog():
    """新增加課（含補課）：選學生 → 日期 → 時間 → 時長 → 備註（選填）。"""
    if not students:
        st.write("還沒有學生，請先到「學生」頁新增。")
        return
    student = st.selectbox("學生", sorted(students, key=lambda s: s.code),
                           format_func=lambda s: f"{s.code} {s.name}")
    slot = current_slot(student.code, slots, today)
    day = st.date_input("日期", value=today, format="YYYY/MM/DD")
    # key 帶學生代號：換學生時，時間、時長會換成那位學生的預設值
    start = st.time_input("時間", value=slot.start if slot else DEFAULT_START,
                          step=timedelta(minutes=10), key=f"ex_start_{student.code}")
    minutes = st.number_input("時長（分鐘）", min_value=10, max_value=600, step=10,
                              value=slot.minutes if slot else 90, key=f"ex_min_{student.code}")
    note = st.text_input("備註（選填）", placeholder="例如：補課、段考加課")
    if st.button("完成", type="primary", width="stretch"):
        save_events_and_close(actions.add_extra(
            events, repo.owner, student.code, day, start, int(minutes), now_taipei(),
            note=note.strip()))


def move_week(delta: int | None):
    """切換週次（None＝回到本週）。"""
    st.session_state.week_offset = 0 if delta is None else st.session_state.week_offset + delta
    close_dialog()


# ── 畫面 ──
st.title("📅 本週")

if "week_offset" not in st.session_state:
    st.session_state.week_offset = 0
c1, c2, c3 = st.columns(3)
c1.button("← 上一週", width="stretch", on_click=move_week, args=(-1,))
c2.button("本週", width="stretch", on_click=move_week, args=(None,))
c3.button("下一週 →", width="stretch", on_click=move_week, args=(1,))

monday = today - timedelta(days=today.weekday()) + timedelta(weeks=st.session_state.week_offset)
sunday = monday + timedelta(days=6)
st.caption(f"{monday:%Y/%m/%d}（一）～ {sunday:%m/%d}（日）")

st.button("＋ 加課", width="stretch", on_click=open_dialog, args=("extra",))

week = lessons(students, slots, events, monday, sunday, now)
if not week:
    st.info("這週沒有課。")

for i in range(7):
    day = monday + timedelta(days=i)
    todays = [x for x in week if x.date == day]
    if not todays:
        continue
    st.markdown(f"**{md_day(day)}**" + ("　（今天）" if day == today else ""))
    for x in todays:
        st.button(lesson_label(x, by_code.get(x.code)), key=f"l_{lesson_key(x)}",
                  width="stretch", on_click=open_dialog, args=(f"lesson:{lesson_key(x)}",))

# 依 session_state 打開視窗
which = st.session_state.get("dialog")
if which == "extra":
    extra_dialog()
elif which and which.startswith("lesson:"):
    found = [x for x in week if lesson_key(x) == which.removeprefix("lesson:")]
    if found:
        lesson_dialog(found[0])
    else:
        close_dialog()

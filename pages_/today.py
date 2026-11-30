"""① 本週（預設頁）：列出這一週每一堂課，點一下就能請假、取消請假、刪除補課。

設計原則：照常上課的課完全不用點（過了開始時間自動算已上課）。
目前開著哪個視窗記在 st.session_state["dialog"]，關掉視窗或完成操作時清除。
"""
from datetime import timedelta

import streamlit as st

from core import actions
from core.ledger import default_handling, unscheduled_owed
from core.models import (
    HANDLING_LABELS, HANDLINGS, KIND_LABELS, MAKEUP, PARENT_LEAVE, TEACHER_LEAVE,
)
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
    """一堂課的識別碼：固定課用「時段＋日期」，補課用事件 id。"""
    return x.event_id if x.is_makeup else f"{x.slot_id}_{x.date}"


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

    if lesson.is_makeup:
        st.write("這是一堂補課。刪除後，待補會自動加回來。")
        if st.button("刪除這堂補課", type="primary", width="stretch"):
            save_events_and_close(actions.remove_event(events, lesson.event_id))
        return

    if lesson.is_leave:
        leave = next(e for e in events if e.event_id == lesson.event_id)
        st.write(f"{KIND_LABELS[leave.kind]}，處理方式：{HANDLING_LABELS.get(leave.handling, '')}")
        if leave.note:
            st.caption(f"備註：{leave.note}")
        if st.button("取消請假", type="primary", width="stretch"):
            save_events_and_close(actions.remove_event(events, lesson.event_id))
        return

    # 還沒請假：家長請假／老師請假，處理方式預設照規則，可以臨時改
    for col, kind in zip(st.columns(2), (PARENT_LEAVE, TEACHER_LEAVE)):
        with col:
            default = default_handling(kind, student) if student else MAKEUP
            handling = st.selectbox("處理方式", HANDLINGS, index=HANDLINGS.index(default),
                                    format_func=HANDLING_LABELS.get, key=f"h_{kind}")
            if st.button(KIND_LABELS[kind], key=f"b_{kind}", type="primary", width="stretch"):
                save_events_and_close(actions.add_leave(
                    events, repo.owner, lesson, kind, handling, now_taipei()))


@st.dialog("＋ 補課", on_dismiss=close_dialog)
def makeup_dialog():
    """新增補課：選學生（尚未安排的排前面）→ 日期 → 時間 → 時長。"""
    if not students:
        st.write("還沒有學生，請先到「學生」頁新增。")
        return
    pending = {s.code: unscheduled_owed(s.code, slots, events) for s in students}
    ordered = sorted(students, key=lambda s: (-pending[s.code], s.code))

    def label(s):
        n = pending[s.code]
        return f"{s.code} {s.name}" + (f"（尚未安排 {n} 堂）" if n else "")

    student = st.selectbox("學生", ordered, format_func=label)
    slot = current_slot(student.code, slots, today)
    day = st.date_input("日期", value=today, format="YYYY/MM/DD")
    # key 帶學生代號：換學生時，時間、時長會換成那位學生的預設值
    start = st.time_input("時間", value=slot.start if slot else DEFAULT_START,
                          step=timedelta(minutes=10), key=f"mk_start_{student.code}")
    minutes = st.number_input("時長（分鐘）", min_value=10, max_value=600, step=10,
                              value=slot.minutes if slot else 90, key=f"mk_min_{student.code}")
    if st.button("完成", type="primary", width="stretch"):
        save_events_and_close(actions.add_makeup(
            events, repo.owner, student.code, day, start, int(minutes), now_taipei()))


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

st.button("＋ 補課", width="stretch", on_click=open_dialog, args=("makeup",))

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
if which == "makeup":
    makeup_dialog()
elif which and which.startswith("lesson:"):
    found = [x for x in week if lesson_key(x) == which.removeprefix("lesson:")]
    if found:
        lesson_dialog(found[0])
    else:
        close_dialog()

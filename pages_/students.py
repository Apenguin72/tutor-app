"""③ 學生：編輯學生資料與每週固定時段。

- 學生代號建立後不能改（請假、補課紀錄都靠它對應）。
- 修改上課時間時不改舊時段，而是讓舊時段結束、再新增一個（SPEC.md 3.2）。
"""
from datetime import timedelta

import pandas as pd
import streamlit as st

from core import actions
from core.models import (
    HANDLING_LABELS, HANDLINGS, MAKEUP, PER_LESSON, PRICE_UNIT_LABELS, WEEKDAY_LABELS,
    Student,
)
from pages_.common import (
    DEFAULT_START, close_dialog, get_repo, load_all, now_taipei, open_dialog, slot_label,
)

repo = get_repo()
students, slots, events = load_all(repo)
by_code = {s.code: s for s in students}
today = now_taipei().date()

RULE_FROM_LABEL = {v: k for k, v in HANDLING_LABELS.items()}
UNIT_FROM_LABEL = {v: k for k, v in PRICE_UNIT_LABELS.items()}
WEEKDAYS = list(range(7))


def weekday_label(i: int) -> str:
    return f"星期{WEEKDAY_LABELS[i]}"


def blank(value) -> str:
    """表格裡的空格可能是 None 或 NaN，一律變成空字串。"""
    return "" if value is None or pd.isna(value) else str(value).strip()


@st.dialog("刪除學生", on_dismiss=close_dialog)
def delete_dialog(student: Student):
    """刪除前確認，並提醒可以改用「結束日期」保留紀錄。"""
    n_slots = sum(1 for s in slots if s.code == student.code)
    n_events = sum(1 for e in events if e.code == student.code)
    st.write(f"確定要刪除 **{student.code} {student.name}** 嗎？"
             f"他的 {n_slots} 個時段和 {n_events} 筆請假／補課紀錄也會一起刪除，無法復原。")
    st.info("如果只是不再上課，建議到時段填寫結束日期，保留過去的紀錄。")
    c1, c2 = st.columns(2)
    if c1.button("確定刪除", type="primary", width="stretch"):
        new_students, new_slots, new_events = actions.delete_student(
            students, slots, events, student.code)
        repo.save_events(new_events)
        repo.save_slots(new_slots)
        repo.save_students(new_students)
        close_dialog()
        st.rerun()
    if c2.button("取消", width="stretch"):
        close_dialog()
        st.rerun()


st.title("👤 學生")

# ── 學生資料 ──
st.subheader("學生資料")
student_df = pd.DataFrame([{
    "代號": s.code, "姓名": s.name, "家長": s.parent, "電話": s.phone, "科目": s.subject,
    "請假規則": HANDLING_LABELS.get(s.leave_rule, HANDLING_LABELS[MAKEUP]),
    "單價": s.price, "計費": PRICE_UNIT_LABELS.get(s.price_unit, "每堂"),
} for s in sorted(students, key=lambda s: s.code)],
    columns=["代號", "姓名", "家長", "電話", "科目", "請假規則", "單價", "計費"])

edited = st.data_editor(
    student_df, hide_index=True, width="stretch", num_rows="fixed", key="student_editor",
    column_config={
        "代號": st.column_config.TextColumn(disabled=True, help="建立後不能修改"),
        "請假規則": st.column_config.SelectboxColumn(
            options=list(HANDLING_LABELS.values()), required=True,
            help="家長請假時的預設處理方式"),
        "單價": st.column_config.NumberColumn(min_value=0, step=50, help="選填，空白就不算金額"),
        "計費": st.column_config.SelectboxColumn(
            options=list(PRICE_UNIT_LABELS.values()), required=True),
    },
)
if students and st.button("儲存學生資料", type="primary"):
    updated = []
    for _, r in edited.iterrows():
        if not blank(r["姓名"]):
            st.error(f"{r['代號']} 的姓名不能空白。")
            st.stop()
        price = blank(r["單價"])
        updated.append(Student(
            owner=repo.owner, code=r["代號"], name=blank(r["姓名"]), parent=blank(r["家長"]),
            phone=blank(r["電話"]), subject=blank(r["科目"]),
            leave_rule=RULE_FROM_LABEL.get(r["請假規則"], MAKEUP),
            price=float(price) if price else None,
            price_unit=UNIT_FROM_LABEL.get(r["計費"], PER_LESSON),
        ))
    repo.save_students(updated)
    st.success("已儲存。")
    st.rerun()

with st.expander("＋ 新增學生"):
    with st.form("add_student", clear_on_submit=True):
        c1, c2 = st.columns(2)
        code = c1.text_input("代號（例如 004）")
        name = c2.text_input("姓名")
        parent = c1.text_input("家長姓名")
        phone = c2.text_input("家長電話")
        subject = st.text_input("科目（可寫「數學、英文」）")
        rule = st.selectbox("家長請假時", HANDLINGS, format_func=HANDLING_LABELS.get)
        c3, c4 = st.columns(2)
        price = c3.number_input("單價（選填）", min_value=0, step=50, value=None)
        unit = c4.selectbox("計費", list(PRICE_UNIT_LABELS), format_func=PRICE_UNIT_LABELS.get)
        if st.form_submit_button("新增", type="primary"):
            code, name = code.strip(), name.strip()
            if not code or not name:
                st.error("代號和姓名都要填。")
            elif code in by_code:
                st.error(f"代號 {code} 已經有人用了。")
            else:
                repo.save_students([*students, Student(
                    owner=repo.owner, code=code, name=name, parent=parent.strip(),
                    phone=phone.strip(), subject=subject.strip(), leave_rule=rule,
                    price=float(price) if price is not None else None, price_unit=unit)])
                st.rerun()

if students:
    with st.expander("刪除學生"):
        target = st.selectbox("要刪除的學生", sorted(students, key=lambda s: s.code),
                              format_func=lambda s: f"{s.code} {s.name}", key="del_target")
        st.button("刪除…", on_click=open_dialog, args=(f"delete:{target.code}",))
        which = st.session_state.get("dialog", "")
        if which.startswith("delete:") and which.removeprefix("delete:") in by_code:
            delete_dialog(by_code[which.removeprefix("delete:")])

# ── 每週固定時段 ──
st.subheader("每週固定時段")
if not students:
    st.info("請先新增學生。")
    st.stop()

ordered_slots = sorted(slots, key=lambda s: (s.code, s.valid_from, s.weekday, s.start))
slot_df = pd.DataFrame([{
    "slot_id": s.slot_id,
    "學生": f"{s.code} {by_code[s.code].name}" if s.code in by_code else s.code,
    "星期": weekday_label(s.weekday),
    "時間": f"{s.start:%H:%M}（{s.minutes} 分鐘）",
    "開始日": s.valid_from,
    "結束日": s.valid_to,
} for s in ordered_slots], columns=["slot_id", "學生", "星期", "時間", "開始日", "結束日"])
slot_df = slot_df.set_index("slot_id")

edited_slots = st.data_editor(
    slot_df, hide_index=True, width="stretch", num_rows="fixed", key="slot_editor",
    disabled=["學生", "星期", "時間", "開始日"],
    column_config={
        "開始日": st.column_config.DateColumn(format="YYYY/MM/DD"),
        "結束日": st.column_config.DateColumn(
            format="YYYY/MM/DD", help="空白＝持續中。不再上課時填最後一天。"),
    },
)
st.caption("表格只能填「結束日」。要改上課時間，請用下面的「修改時段」，過去的紀錄才不會被改掉。")
if slots and st.button("儲存結束日", type="primary"):
    updated = []
    for s in slots:
        value = edited_slots.loc[s.slot_id, "結束日"]
        valid_to = None if value is None or pd.isna(value) else pd.Timestamp(value).date()
        if valid_to is not None and valid_to < s.valid_from:
            st.error(f"{slot_label(s, by_code.get(s.code))}：結束日不能早於開始日 {s.valid_from}。")
            st.stop()
        updated.append(type(s)(**{**s.__dict__, "valid_to": valid_to}))
    repo.save_slots(updated)
    st.success("已儲存。")
    st.rerun()

with st.expander("＋ 新增時段"):
    with st.form("add_slot", clear_on_submit=True):
        who = st.selectbox("學生", sorted(students, key=lambda s: s.code),
                           format_func=lambda s: f"{s.code} {s.name}")
        c1, c2, c3 = st.columns(3)
        weekday = c1.selectbox("星期", WEEKDAYS, format_func=weekday_label)
        start = c2.time_input("開始時間", value=DEFAULT_START, step=timedelta(minutes=10))
        minutes = c3.number_input("時長（分鐘）", min_value=10, max_value=600, step=10, value=90)
        valid_from = st.date_input("從哪天開始", value=today, format="YYYY/MM/DD")
        if st.form_submit_button("新增", type="primary"):
            repo.save_slots(actions.add_slot(slots, repo.owner, who.code, weekday, start,
                                             int(minutes), valid_from))
            st.rerun()

active = [s for s in ordered_slots if s.valid_to is None or s.valid_to >= today]
with st.expander("修改時段（改上課時間）"):
    if not active:
        st.write("目前沒有進行中的時段。")
    else:
        old = st.selectbox("要修改的時段", active,
                           format_func=lambda s: slot_label(s, by_code.get(s.code)))
        # 表單的 key 帶 slot_id：換時段時，預設值會換成那個時段的設定
        with st.form(f"change_slot_{old.slot_id}"):
            c1, c2, c3 = st.columns(3)
            weekday = c1.selectbox("新的星期", WEEKDAYS, index=old.weekday,
                                   format_func=weekday_label)
            start = c2.time_input("新的開始時間", value=old.start, step=timedelta(minutes=10))
            minutes = c3.number_input("新的時長（分鐘）", min_value=10, max_value=600,
                                      step=10, value=old.minutes)
            effective = st.date_input("從哪天開始", value=max(today, old.valid_from + timedelta(days=1)),
                                      format="YYYY/MM/DD")
            st.caption("舊時段會在這天的前一天結束，之前的課和請假紀錄都不會變。")
            if st.form_submit_button("修改", type="primary"):
                try:
                    repo.save_slots(actions.change_slot(
                        slots, old.slot_id, weekday, start, int(minutes), effective))
                except ValueError as err:
                    st.error(str(err))
                else:
                    st.rerun()

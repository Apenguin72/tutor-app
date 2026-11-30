"""② 帳本：選月份，看每位學生的堂數與月底待補，可以看明細、匯出 Excel。"""

import streamlit as st

from core.export import ledger_workbook, lesson_table, summary_table
from core.ledger import month_ledger
from core.schedule import orphan_leaves
from pages_.common import get_repo, load_all, md_day, now_taipei

repo = get_repo()
students, slots, events = load_all(repo)
by_code = {s.code: s for s in students}
now = now_taipei()
today = now.date()

st.title("📒 帳本")


def month_options() -> list[tuple[int, int]]:
    """可選的月份：最早的時段開始月份（最多往前 24 個月）到下個月。"""
    first = min([s.valid_from for s in slots] + [today])
    y, m = max((first.year, first.month), (today.year - 2, today.month))
    end =(today.year + (today.month == 12), today.month % 12 + 1)
    result = []
    while (y, m) <= end:
        result.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return result


options = month_options()
year, month = st.selectbox("月份", options, index=options.index((today.year, today.month)),
                           format_func=lambda ym: f"{ym[0]} 年 {ym[1]} 月")

rows = month_ledger(students, slots, events, year, month, now)
with_amount = any(s.price is not None for s in students)

if not rows:
    st.info("還沒有學生，請先到「學生」頁新增。")
    st.stop()

st.dataframe(summary_table(rows, with_amount), hide_index=True, width="stretch",
             column_config={"應收": st.column_config.NumberColumn(format="%d")})
st.caption("實上＝已上的固定課＋已上的補課（今天以後的課還不算）。"
           "月底待補＝到月底為止，要補課的請假減掉補課。"
           + ("應收＝（實上＋照收的請假）× 單價，單價空白的學生不計算。" if with_amount else ""))

for r in rows:
    if r.over_makeup:
        st.info(f"{r.code} {r.name}：到月底補課比要補的請假多 {r.over_makeup} 堂，請確認。")

orphans = orphan_leaves(slots, events)
if orphans:
    lines = "\n".join(
        f"- {e.code} {by_code[e.code].name if e.code in by_code else ''}　"
        f"{md_day(e.lesson_date) if e.lesson_date else '（無日期）'}"
        for e in orphans)
    st.warning("以下請假指向已經不存在的課（可能是時段改過），計算時已忽略：\n" + lines)

st.download_button(
    "匯出 Excel",
    data=ledger_workbook(rows, with_amount),
    file_name=f"出缺勤帳本_{year}-{month:02d}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
)

st.subheader("學生明細")
row = st.selectbox("選一位學生", rows, format_func=lambda r: f"{r.code} {r.name}")
if row.lessons:
    st.dataframe(lesson_table(row.lessons), hide_index=True, width="stretch")
else:
    st.write("這個月沒有課。")

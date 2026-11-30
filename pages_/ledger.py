"""② 月結算：選月份，看每位學生這個月實上幾堂、應收多少，可以看明細、匯出 Excel。"""
import streamlit as st

from core.export import lesson_table, settlement_workbook, summary_table
from core.ledger import month_settlement
from core.schedule import orphan_leaves
from pages_.common import blank_missing, get_repo, load_all, md_day, now_taipei

repo = get_repo()
students, slots, events = load_all(repo)
by_code = {s.code: s for s in students}
now = now_taipei()
today = now.date()

st.title("💰 月結算")


def month_options() -> list[tuple[int, int]]:
    """可選的月份：最早的時段開始月份（最多往前 24 個月）到下個月。"""
    first = min([s.valid_from for s in slots] + [today])
    y, m = max((first.year, first.month), (today.year - 2, today.month))
    end = (today.year + (today.month == 12), today.month % 12 + 1)
    result = []
    while (y, m) <= end:
        result.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return result


options = month_options()
year, month = st.selectbox("月份", options, index=options.index((today.year, today.month)),
                           format_func=lambda ym: f"{ym[0]} 年 {ym[1]} 月")

rows = month_settlement(students, slots, events, year, month, now)
if not rows:
    st.info("還沒有學生，請先到「學生」頁新增。")
    st.stop()

table, config = blank_missing(summary_table(rows))
st.dataframe(table, hide_index=True, width="stretch", column_config=config)
caption = "實上＝已上課的固定課＋加課；應收＝實上 × 單價。請假不計費，單價空白的學生不算金額。"
if any(r.upcoming for r in rows):
    caption += "這個月還有課沒上，應收只算到目前為止已上的課。"
st.caption(caption)

orphans = orphan_leaves(slots, events)
if orphans:
    lines = "\n".join(
        f"- {e.code} {by_code[e.code].name if e.code in by_code else ''}　"
        f"{md_day(e.lesson_date) if e.lesson_date else '（無日期）'}"
        for e in orphans)
    st.warning("以下請假指向已經不存在的課（可能是時段改過），計算時已忽略：\n" + lines)

st.download_button(
    "匯出 Excel",
    data=settlement_workbook(rows),
    file_name=f"月結算_{year}-{month:02d}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
)

st.subheader("學生明細")
row = st.selectbox("選一位學生", rows, format_func=lambda r: f"{r.code} {r.name}")
if row.lessons:
    st.dataframe(lesson_table(row.lessons), hide_index=True, width="stretch")
else:
    st.write("這個月沒有課。")

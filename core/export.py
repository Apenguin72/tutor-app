"""匯出 Excel：總表（含合計列）＋每位學生一個明細工作表。

只把月結算資料轉成 Excel 檔的位元組（bytes），由畫面提供下載，不會寫入硬碟。
"""
from __future__ import annotations

import io
import re

import pandas as pd

from core.ledger import MonthRow, total_row
from core.models import EXTRA_TAG, STATUS_LABELS, WEEKDAY_LABELS, Lesson

SUMMARY_COLUMNS = ["代號", "姓名", "排定", "請假", "加課", "實上", "還沒上", "單價", "應收"]


def _money(value: float | None):
    """金額取整數；空白維持空白。"""
    return None if value is None else round(value)


def summary_table(rows: list[MonthRow]) -> pd.DataFrame:
    """月結算總表：每位學生一列，最後一列是合計。畫面和 Excel 共用。"""
    data = [{
        "代號": r.code, "姓名": r.name, "排定": r.scheduled, "請假": r.leave,
        "加課": r.extra, "實上": r.attended, "還沒上": r.upcoming,
        "單價": _money(r.price), "應收": _money(r.amount),
    } for r in rows]
    t = total_row(rows)
    data.append({
        "代號": "合計", "姓名": "", "排定": t.scheduled, "請假": t.leave, "加課": t.extra,
        "實上": t.attended, "還沒上": t.upcoming, "單價": None, "應收": _money(t.amount),
    })
    df = pd.DataFrame(data, columns=SUMMARY_COLUMNS)
    # 有空白時 pandas 會變成小數，改成可以有空白的整數
    return df.astype({"單價": "Int64", "應收": "Int64"})


def lesson_table(lessons: list[Lesson]) -> pd.DataFrame:
    """某位學生每一堂的明細（拿來和家長對帳）。"""
    return pd.DataFrame([{
        "日期": f"{x.date.month}/{x.date.day}（{WEEKDAY_LABELS[x.date.weekday()]}）",
        "時間": f"{x.start:%H:%M}–{x.end:%H:%M}",
        "狀態": STATUS_LABELS[x.status],
        "類型": EXTRA_TAG if x.is_extra else "固定課",
        "備註": x.note,
    } for x in lessons], columns=["日期", "時間", "狀態", "類型", "備註"])


def _sheet_name(text: str) -> str:
    """Excel 工作表名稱最多 31 字，且不能有 []:*?/\\。"""
    return re.sub(r"[\[\]:*?/\\]", "_", text)[:31]


def settlement_workbook(rows: list[MonthRow]) -> bytes:
    """產生月結算的 Excel 檔內容。"""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_table(rows).to_excel(writer, sheet_name="總表", index=False)
        for r in rows:
            lesson_table(r.lessons).to_excel(
                writer, sheet_name=_sheet_name(f"{r.code} {r.name}"), index=False)
        for ws in writer.sheets.values():
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 14
    return buffer.getvalue()

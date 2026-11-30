"""匯出 Excel：總表＋每位學生一個明細工作表。

只把帳本資料轉成 Excel 檔的位元組（bytes），由畫面提供下載，不會寫入硬碟。
"""
from __future__ import annotations

import io
import re

import pandas as pd

from core.ledger import LedgerRow
from core.models import HANDLING_LABELS, STATUS_LABELS, WEEKDAY_LABELS, Lesson


def summary_table(rows: list[LedgerRow], with_amount: bool) -> pd.DataFrame:
    """帳本總表（每位學生一列）。畫面和 Excel 共用。"""
    data = []
    for r in rows:
        item = {
            "代號": r.code, "姓名": r.name, "排定": r.scheduled, "實上": r.attended,
            "家長請假": r.parent_leave,
            "　要補課": r.parent_leave_makeup,
            "　不收費": r.parent_leave_no_charge,
            "　照收": r.parent_leave_charge,
            "老師請假": r.teacher_leave, "補課": r.makeups, "月底待補": r.owed,
        }
        if with_amount:
            item["應收"] = None if r.amount is None else round(r.amount)
        data.append(item)
    return pd.DataFrame(data)


def lesson_table(lessons: list[Lesson]) -> pd.DataFrame:
    """某位學生每一堂的明細（拿來和家長對帳）。"""
    return pd.DataFrame([{
        "日期": f"{x.date.month}/{x.date.day}（{WEEKDAY_LABELS[x.date.weekday()]}）",
        "時間": f"{x.start:%H:%M}–{x.end:%H:%M}",
        "狀態": STATUS_LABELS[x.status],
        "請假處理": HANDLING_LABELS.get(x.handling, "") if x.is_leave else "",
    } for x in lessons], columns=["日期", "時間", "狀態", "請假處理"])


def _sheet_name(text: str) -> str:
    """Excel 工作表名稱最多 31 字，且不能有 []:*?/\\。"""
    return re.sub(r"[\[\]:*?/\\]", "_", text)[:31]


def ledger_workbook(rows: list[LedgerRow], with_amount: bool) -> bytes:
    """產生出缺勤帳本的 Excel 檔內容。"""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_table(rows, with_amount).to_excel(writer, sheet_name="總表", index=False)
        for r in rows:
            lesson_table(r.lessons).to_excel(
                writer, sheet_name=_sheet_name(f"{r.code} {r.name}"), index=False)
        for ws in writer.sheets.values():
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 16
    return buffer.getvalue()

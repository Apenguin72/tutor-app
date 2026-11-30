"""三個頁面共用的小工具：取得 Repository、現在時間、顯示文字。"""
from __future__ import annotations

from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from core.models import WEEKDAY_LABELS, Lesson, Slot, Student
from storage.csv_repo import CsvRepository

ROOT = Path(__file__).resolve().parent.parent
TAIPEI = ZoneInfo("Asia/Taipei")
LOCAL_OWNER = "local@example.com"  # 本機 CSV 模式固定用這個 owner


def now_taipei() -> datetime:
    """台北現在時間（不帶時區），傳給 core/ 的 now 參數。"""
    return datetime.now(TAIPEI).replace(tzinfo=None)


def get_repo() -> CsvRepository:
    """取得 Repository：資料存在本機 data/ 的 CSV 檔，第一次執行時複製範例資料。"""
    return CsvRepository(LOCAL_OWNER, ROOT / "data", ROOT / "data" / "sample")


def load_all(repo):
    """一次讀出學生、時段、事件。"""
    return repo.load_students(), repo.load_slots(), repo.load_events()


def md_day(d: date) -> str:
    """例如：週三 11/25"""
    return f"週{WEEKDAY_LABELS[d.weekday()]} {d.month}/{d.day}"


def student_label(s: Student | None, code: str = "") -> str:
    """例如：001 王小明（數學）"""
    if s is None:
        return f"{code}（已刪除的學生）"
    return f"{s.code} {s.name}" + (f"（{s.subject}）" if s.subject else "")


def lesson_label(x: Lesson, s: Student | None) -> str:
    """例如：週三 11/25　18:00–19:30　001 王小明（數學）　✅ 已上課（加課會多「➕ 加課」）"""
    return (f"{md_day(x.date)}　{x.start:%H:%M}–{x.end:%H:%M}　"
            f"{student_label(s, x.code)}　{x.label}")


def slot_label(slot: Slot, s: Student | None) -> str:
    """例如：001 王小明　每週三 18:00（90 分鐘）"""
    name = f"{slot.code} {s.name}" if s else slot.code
    return f"{name}　每週{WEEKDAY_LABELS[slot.weekday]} {slot.start:%H:%M}（{slot.minutes} 分鐘）"


def current_slot(code: str, slots: list[Slot], today: date) -> Slot | None:
    """某學生今天仍有效的第一個時段（給加課當預設時間、時長）。"""
    active = [s for s in slots if s.code == code and s.valid_from <= today
              and (s.valid_to is None or s.valid_to >= today)]
    if not active:
        active = [s for s in slots if s.code == code]
    return sorted(active, key=lambda s: (s.weekday, s.start))[0] if active else None


def phone_link(phone: str) -> str:
    """把電話變成可以直接撥打的連結。"""
    digits = "".join(ch for ch in phone if ch.isdigit() or ch == "+")
    return f"[{phone}](tel:{digits})" if digits else "（未填）"


DEFAULT_START = time(18, 0)


def open_dialog(name: str) -> None:
    """記下要打開哪個視窗（按鈕的 on_click 用）。"""
    st.session_state["dialog"] = name


def close_dialog() -> None:
    """關閉視窗（完成操作或按 ✕ 時呼叫）。"""
    st.session_state.pop("dialog", None)


def blank_missing(df):
    """顯示用：把有空值（None、NaN、<NA>）的欄位改成文字，空值顯示成空白而不是「None」。

    回傳（表格, column_config）。改成文字的欄位設定為靠右對齊，看起來仍像數字。
    """
    df = df.copy()
    config = {}
    for col in df.columns:
        if df[col].isna().any():
            df[col] = [("" if pd.isna(v) else str(v)) for v in df[col]]
            config[col] = st.column_config.TextColumn(alignment="right")
    return df, config

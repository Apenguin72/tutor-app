"""Streamlit 進入點：設定頁面、選擇儲存模式、頁面導覽。

執行：streamlit run app.py
"""
import streamlit as st

from pages_.common import storage_mode

st.set_page_config(page_title="家教上課帳本", page_icon="📒", layout="centered")

if storage_mode() != "csv":
    # Google 試算表與 Google 登入在里程碑 3、4 加入
    st.error("目前只支援本機 CSV 模式。請把 .streamlit/secrets.toml 的 storage_mode 設為 \"csv\"。")
    st.stop()

pages = [
    st.Page("pages_/today.py", title="本週", icon="📅", default=True),
    st.Page("pages_/ledger.py", title="月結算", icon="💰"),
    st.Page("pages_/students.py", title="學生", icon="👤"),
]
st.navigation(pages, position="top").run()

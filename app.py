"""Streamlit 進入點：設定頁面、頁面導覽。

執行：streamlit run app.py（資料存在本機 data/ 的 CSV 檔，不需要登入）
"""
import streamlit as st

st.set_page_config(page_title="家教上課帳本", page_icon="📒", layout="centered")

pages = [
    st.Page("pages_/today.py", title="本週", icon="📅", default=True),
    st.Page("pages_/ledger.py", title="月結算", icon="💰"),
    st.Page("pages_/students.py", title="學生", icon="👤"),
]
st.navigation(pages, position="top").run()

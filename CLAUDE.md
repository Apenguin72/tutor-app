# 家教出缺勤帳本（C 組期末專題）

完整規格見 `SPEC.md`，訪談與驗證見 `docs/訪談大綱.md`。

## 一定要遵守
- **只能使用 Python。** 不可以新增或撰寫 HTML、CSS、JavaScript 檔案。介面用 Streamlit。
- 計算邏輯放在 `core/`，必須是純函式：不 import streamlit、不連網路、「今天」由參數傳入。
- 修改 `core/` 後執行 `pytest`，全部通過才能 commit。
- 時區 Asia/Taipei；日期用 `datetime.date`。
- 介面文字用繁體中文（台灣用語）。
- `.streamlit/secrets.toml`、任何金鑰檔都不能 commit。
- 範例資料只能是虛構的人名和電話。
- 計費與補課規則集中在 `core/ledger.py`，之後會依訪談結果修改，寫清楚註解。

## 開發習慣
- 依 SPEC.md 第 7 節的里程碑順序進行，每完成一個就 commit 並 push，commit 訊息用中文。
- 每個里程碑完成後，告訴我：完成了什麼、怎麼執行（`streamlit run app.py`、`pytest`）、有哪些地方需要我決定。
- 程式要讓組員看得懂：函式加上簡短的中文 docstring，避免過度抽象。組員必須能在報告和簡報中說明每個模組在做什麼。

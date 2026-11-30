# 家教上課帳本（C 組期末專題）

記錄每堂課最後發生了什麼（上課、請假、加課），月底自動算出每位學生的實上堂數與應收學費（按堂計費）。

- 規格：`SPEC.md`
- 訪談大綱與紀錄：`docs/訪談大綱.md`、`docs/訪談紀錄.md`
- v1（HTML／JavaScript 版 PWA）保留在 `js-prototype` 分支，作為「改版與反思」的證據。

## 安裝（第一次）

需要 Python 3.11 以上。在專案資料夾執行：

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 執行

```powershell
.venv\Scripts\activate
streamlit run app.py      # 開啟網頁介面（瀏覽器會自動打開）
pytest                    # 執行測試
```

目前是**本機 CSV 模式**：資料存在 `data/` 的三個 CSV 檔，不需要登入。
第一次執行時會從 `data/sample/` 複製虛構的範例資料；想重新開始，刪掉 `data/*.csv` 即可。
（Google 試算表與 Google 登入在里程碑 3、4 加入。）

## 程式架構

| 資料夾／檔案 | 做什麼 |
|---|---|
| `core/models.py` | 資料長什麼樣子：學生、固定時段、例外事件、課程 |
| `core/schedule.py` | 把固定時段展開成一堂堂的課，套上請假與加課，判斷已上／還沒上 |
| `core/ledger.py` | 月結算：排定、請假、加課、實上、還沒上、應收、合計。**所有計費規則都在這裡** |
| `core/actions.py` | 請假、取消請假、加課、刪除加課、修改時段、刪除學生 |
| `core/export.py` | 匯出 Excel |
| `storage/` | 讀寫資料（`base.py` 是介面，`csv_repo.py` 是本機 CSV） |
| `app.py`、`pages_/` | Streamlit 畫面：本週、月結算、學生 |
| `tests/` | pytest 測試 |

`core/` 不 import Streamlit、不連網路，「現在時間」由參數傳入，所以可以直接用 pytest 測試。

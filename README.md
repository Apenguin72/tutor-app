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

## 資料存在哪裡

這是課程作業的原型：**資料只存在本機**，`data/` 資料夾裡的三個 CSV 檔（`students.csv`、`slots.csv`、`events.csv`），不需要登入，也不連任何雲端服務。

- 第一次執行時，會從 `data/sample/` 複製**虛構的**範例資料。
- 想回到範例資料重新開始：關掉程式，刪掉 `data/*.csv`，再執行一次。
- `data/*.csv` 不會進 Git（見 `.gitignore`），只有 `data/sample/` 的範例資料會。
- CSV 可以直接用 Excel 打開查看（UTF-8 含 BOM，中文不會亂碼）。

## 展示方式

課堂展示時**在本機執行** `streamlit run app.py`，瀏覽器會自動打開 `http://localhost:8501`。
同一個 Wi-Fi 的手機也可以打開終端機顯示的 Network URL 來操作。

## 選用：用 Streamlit Community Cloud 部署免登入示範版（只用虛構資料）

如果想給助教或同學一個網址試用，可以免費部署到 Streamlit Community Cloud。

> ⚠️ 示範版**沒有登入**，任何拿到網址的人都能看到和修改資料，所以**只能放 `data/sample/` 的虛構資料**，不可以輸入真實學生或家長的資料。
> 雲端主機重新啟動（例如閒置一段時間後休眠、或重新部署）時，`data/*.csv` 會消失，資料會回到範例資料。

1. 確認 GitHub 上的 `main` 分支是最新版本，而且 `data/sample/` 裡只有虛構資料。
2. 打開 <https://share.streamlit.io>，用 GitHub 帳號登入，第一次使用時授權 Streamlit 讀取你的 repository。
3. 按「Create app」→ 選「Deploy a public app from GitHub」。
4. 填入：
   - Repository：`<你的帳號>/tutor-app`
   - Branch：`main`
   - Main file path：`app.py`
   - App URL：自訂一個網址（選填）
5. 打開「Advanced settings」，Python version 選 3.13（或 3.11 以上的版本）。**不需要**填任何 Secrets。
6. 按「Deploy」，等它安裝 `requirements.txt` 的套件（約 1～3 分鐘），完成後就會出現網址。
7. 之後 push 到 `main`，示範版會自動更新。不需要時可以在 share.streamlit.io 的 app 選單按「Delete」刪除。

時區由程式指定為 Asia/Taipei，所以雲端主機在國外也會用台灣時間判斷「已上課」。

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

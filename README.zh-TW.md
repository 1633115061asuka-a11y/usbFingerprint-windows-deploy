# USB 指紋門禁系統

這是一個以 Python 撰寫的桌面指紋門禁應用：結合 Tkinter 圖形介面、設備供應商的 USB 指紋 SDK、MySQL 資料庫與本地指紋特徵快取，支援指紋登記、辨識與員工對應。

**作者：** Luna — 個人項目。

## 功能

- **指紋登記**：擷取指紋、分配指紋 ID 並儲存特徵。
- **指紋辨識**：透過本地特徵快取或設備緩衝區辨識指紋，並對應到員工資料。
- **員工對應**：以本地 JSON 檔管理指紋 ID 與員工編號／姓名的對應，並自動備份。
- **MySQL 持久化**：把卡號、指紋 ID 與特徵資料存入 `sys_st_fingerprint`。
- **本地檔案快取**：把指紋特徵檔鏡像到 `fp/`，加快重新載入並支援離線恢復。
- **圖形介面**：Tkinter 介面，包含員工表格、登記控制、設備連線狀態與事件記錄。
- **背景服務模式**：`serviceMode/fingerprint_service.py` 提供無介面的驗證服務與回呼。
- **多語言介面**：`locales/` 下有英文、簡體中文與越南文資源。
- **跨平台輔助**：Windows／Linux 平台偵測、SDK 函式庫選擇、程序工具與跨執行緒 UI 訊息處理。

## 架構

| 模組 | 職責 |
|---|---|
| `mainFP.py` | 應用入口；啟動日誌、訊號處理與 GUI |
| `gui.py` | Tkinter 介面；以非阻塞方式執行設備與背景工序 |
| `device.py` | 透過供應商 SDK 執行登記／辨識；本地特徵快取 |
| `database.py` | MySQL 連線管理與指紋資料 CRUD |
| `config_manager.py` | 指紋與員工對應、ID 分配與設定備份 |
| `task_manager.py` | 優先權任務佇列與工作執行緒 |
| `text_queue.py` | 執行緒安全的 UI 訊息佇列 |
| `timer_manager.py` | 具名計時器，用於設備與 UI 的定期工作 |
| `language_manager.py` | 語系載入、翻譯查詢與執行期語言切換 |
| `platform_utils.py` | Windows／Linux 偵測、SDK 路徑、檔案鎖與暫存路徑 |
| `fpsdk/` | 以 ctypes 包裝供應商指紋 SDK 的 Python 層 |
| `serviceMode/` | 無介面的驗證服務與使用範例 |

## 項目結構

```
usbFingerprint-windows-deploy/
├── mainFP.py                # GUI 應用入口
├── gui.py                   # Tkinter 介面
├── device.py                # 指紋設備操作
├── database.py              # MySQL 持久化
├── config_manager.py        # 員工／指紋對應 JSON
├── task_manager.py          # 背景任務佇列
├── timer_manager.py         # 具名計時器
├── text_queue.py            # 執行緒安全 UI 訊息
├── language_manager.py      # 執行期多語言
├── platform_utils.py        # 跨平台輔助
├── fpsdk/                   # 供應商 SDK 包裝（只含 Python 原始碼）
├── locales/                 # en／zh／vi 翻譯資源
├── serviceMode/             # 無介面指紋驗證服務
├── sql/create_st_fingerprint_simple.sql
└── requirements.txt
```

## 安裝與執行

1. **安裝指紋驅動與 SDK。** 本儲存庫不包含供應商的二進位檔、Windows 驅動安裝程式或指紋資料。請從設備供應商安裝，並把函式庫放到 `fpsdk/` 預期的 `fpsdk/lib/<platform>/` 位置。
2. **安裝 Python 依賴**
   ```bash
   pip install -r requirements.txt
   ```
3. **建立資料表**：執行 `sql/create_st_fingerprint_simple.sql`（MySQL 5.7+／8）。
4. **設定資料庫連線**（原始碼讀取以下環境變數，預設值為本機佔位設定）：
   ```
   FP_DB_HOST=127.0.0.1
   FP_DB_PORT=3306
   FP_DB_USER=root
   FP_DB_PASSWORD=
   FP_DB_NAME=sharptoolsdb
   ```
5. **啟動應用**
   ```bash
   python mainFP.py
   ```
   首次執行時會建立預設的 `fingerprint.json` 對應檔與本地 `fp/` 目錄。

無介面驗證服務的使用方式可參考 `serviceMode/sampleUse.py`。

## 工程亮點

- 把應用拆分為 UI 層、設備層、持久化層與數個小型單例服務，職責清晰。
- 以優先權任務佇列及工作執行緒處理耗時的設備／資料庫操作，避免凍結 Tkinter 事件迴圈。
- 以訊息佇列進行執行緒安全的 UI 更新，並透過輪替日誌檔記錄事件。
- 員工對應檔以原子方式寫入並保留備份；本地保留指紋特徵快取以加快辨識。
- 支援執行期語言切換與觀察者通知，已備有英文、中文及越南文資源。
- 透過平台輔助層支援 Windows 與 Linux，並按平台選擇 SDK 函式庫。

## 已知限制

- 需要支援的指紋讀取器與供應商專有 SDK 函式庫；硬件與二進位檔均不在儲存庫內。
- 桌面應用為單機使用；沒有 HTTP API 或多用戶伺服器。
- GUI 以 Tkinter 實作，主要針對 Windows 桌面部署；Linux 支援存在於程式碼中但較少測試。
- 儲存庫不包含任何指紋樣本或真實員工紀錄。

## 儲存庫內容說明

本儲存庫只包含原始碼。已編譯的 `.pyc`、供應商驅動安裝程式、專有 SDK 函式庫、指紋特徵、日誌與本地設定檔均沒有提交。

# 一站式「公司名稱及所營事業登記預查」半自動申請腳本

案件資料：複製 `application.example.json` 為 `application.json` 後填寫（`application.json` 已被 .gitignore 排除，不會上傳）。

## 執行環境（事務所 Windows 電腦）
- 已安裝 Chrome、讀卡機、**HiCOS 卡片管理工具**（內政部憑證管理中心）
- Python 3.10 以上

## 第一次安裝（只要做一次）
```bat
pip install playwright
```
不需要執行 `playwright install`；腳本直接使用本機的 Chrome。

## 每次申請
1. 編輯 `application.json`，把所有 `TODO_` 開頭的欄位補齊，並確認名稱順位與所營事業代碼
2. 在本資料夾開啟命令提示字元，執行：
   ```bat
   python onestop_precheck.py
   ```
3. 依畫面提示操作：
   - **步驟 1**：插卡登入 → 進入預查申請表 → 回到黑色視窗按 Enter
   - **步驟 2～3**：腳本自動填欄位，未填到的會列在清單中，請手動補上，然後換頁並按 Enter
   - **步驟 4**：逐頁核對 → **自己按送出** → 下載收件回執
4. 回執及 `screenshots\` 內的截圖存到案件資料夾的 `01_名稱預查\`

## 注意
- 腳本**不會**自動送出或繳費（內建防護，遇到「送出／繳費」按鈕會拒絕點擊）。
- 一站式網站的欄位名稱若改版，腳本可能抓不到欄位。這時只會列成「需手動處理」，不會填錯位置。
  若某欄每次都抓不到，把該頁的截圖給我，我再調整 `onestop_precheck.py` 的對應標籤。
- `chrome-profile\` 資料夾保存登入狀態，請勿分享。`application.json` 含個資，請勿上傳到公開位置。

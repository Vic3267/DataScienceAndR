"""
一站式線上申請：公司名稱及所營事業登記預查  半自動填表腳本

流程：
  1. 開啟本機 Chrome（使用獨立設定檔，保留 HiCOS 元件與登入狀態）
  2. 由「人」插卡、輸入 PIN 登入，並點進預查申請表頁面
  3. 腳本依 application.json 自動填入名稱、所營事業、申請人／代理人資料
  4. 找不到的欄位列出清單，由人手動補填
  5. 腳本「絕不」按下送出——最後送件一律由人確認後自行點擊

使用：
  python onestop_precheck.py                 # 預設讀 application.json
  python onestop_precheck.py other_case.json # 指定其他案件
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright, Page, Locator, TimeoutError as PWTimeout

HERE = Path(__file__).resolve().parent
START_URL = "https://onestop.nat.gov.tw/"
PROFILE_DIR = HERE / "chrome-profile"
SHOT_DIR = HERE / "screenshots"

# 不會被點擊的按鈕文字（安全防護）
FORBIDDEN_BUTTONS = ("送出", "確認送件", "申請送出", "繳費", "付款")

missing: list[str] = []
filled: list[str] = []


def pause(msg: str) -> None:
    print()
    print("=" * 60)
    print(msg)
    print("=" * 60)
    input("完成後請按 Enter 繼續…")


def first_visible(candidates: list[Locator]) -> Locator | None:
    for loc in candidates:
        try:
            if loc.count() > 0 and loc.first.is_visible():
                return loc.first
        except Exception:
            continue
    return None


def find_input(page: Page, labels: list[str]) -> Locator | None:
    """依欄位標籤文字尋找輸入框；依序嘗試多種寫法。"""
    cands: list[Locator] = []
    for lb in labels:
        cands += [
            page.get_by_label(lb, exact=False),
            page.get_by_placeholder(lb, exact=False),
            # 表格式版面：<th>標籤</th><td><input></td>
            page.locator(f"xpath=//*[self::th or self::td or self::label or self::span]"
                         f"[contains(normalize-space(.), '{lb}')]"
                         f"/following::*[self::input[not(@type='hidden')] or self::textarea or self::select][1]"),
        ]
    return first_visible(cands)


def fill(page: Page, field: str, labels: list[str], value: str | None) -> None:
    if not value or str(value).startswith("TODO"):
        missing.append(f"{field}（application.json 尚未填寫）")
        return
    loc = find_input(page, labels)
    if loc is None:
        missing.append(f"{field} = {value}")
        return
    try:
        tag = loc.evaluate("e => e.tagName.toLowerCase()")
        if tag == "select":
            loc.select_option(label=value)
        else:
            loc.fill(str(value))
        filled.append(f"{field} = {value}")
    except Exception as e:
        missing.append(f"{field} = {value}（填入失敗：{e.__class__.__name__}）")


def safe_click(page: Page, texts: list[str]) -> bool:
    for t in texts:
        if any(f in t for f in FORBIDDEN_BUTTONS):
            raise RuntimeError(f"安全防護：腳本不允許點擊「{t}」")
        btn = first_visible([
            page.get_by_role("button", name=t),
            page.get_by_role("link", name=t),
            page.locator(f"input[type=button][value*='{t}']"),
        ])
        if btn:
            btn.click()
            page.wait_for_timeout(800)
            return True
    return False


def fill_names(page: Page, names: list[str]) -> None:
    for i, name in enumerate(names, start=1):
        # 預查表通常為「第1順位」…「第5順位」或「名稱1」…；只填特取名稱+業別的版面亦常見
        fill(page, f"第{i}順位名稱", [f"第{i}順位", f"第 {i} 順位", f"名稱{i}", f"名稱 {i}", f"預查名稱{i}"], name)


def fill_business(page: Page, items: list[dict]) -> None:
    for it in items:
        loc = find_input(page, ["所營事業代碼", "營業項目代碼", "營業項目", "所營事業"])
        if loc is None:
            missing.append(f"所營事業 {it['code']} {it['name']}")
            continue
        try:
            loc.fill(it["code"])
            if not safe_click(page, ["新增", "加入", "增加"]):
                loc.press("Enter")
            filled.append(f"所營事業 {it['code']} {it['name']}")
        except Exception as e:
            missing.append(f"所營事業 {it['code']} {it['name']}（{e.__class__.__name__}）")


def fill_person(page: Page, prefix: str, p: dict) -> None:
    fill(page, f"{prefix}姓名", [f"{prefix}姓名", f"{prefix}名稱"], p.get("name"))
    fill(page, f"{prefix}身分證字號", [f"{prefix}身分證", f"{prefix}統一編號", "身分證統一編號"], p.get("id_number"))
    fill(page, f"{prefix}電話", [f"{prefix}電話", f"{prefix}聯絡電話"], p.get("phone"))
    fill(page, f"{prefix}地址", [f"{prefix}地址", f"{prefix}通訊地址"], p.get("address"))
    if "email" in p:
        fill(page, f"{prefix}Email", ["電子郵件", "Email", "E-mail"], p.get("email"))


def main() -> None:
    cfg_path = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "application.json"
    data = json.loads(cfg_path.read_text(encoding="utf-8"))
    SHOT_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            channel="chrome",          # 使用本機安裝的 Chrome（HiCOS 才能運作）
            headless=False,
            no_viewport=True,
            args=["--start-maximized"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(START_URL)

        pause("步驟 1：請插入自然人憑證並登入一站式網站，\n"
              "然後點選「公司名稱及所營事業登記預查」，進入申請表第一頁。")
        page = ctx.pages[-1]  # 若網站另開分頁，切到最新分頁

        print("\n→ 填寫組織型態與預查名稱…")
        fill(page, "組織型態", ["組織型態", "組織別", "公司組織"], data.get("organization_type"))
        fill(page, "公司所在地", ["所在地", "縣市", "受理機關"], data.get("company_city"))
        fill_names(page, data["names"])

        pause("步驟 2：請檢查畫面上的名稱欄位；未填到的請手動補上，\n"
              "然後前進到「所營事業」頁面（若在同一頁可直接按 Enter）。")
        page = ctx.pages[-1]
        print("\n→ 填寫所營事業…")
        fill_business(page, data["business_items"])

        pause("步驟 3：請檢查所營事業；然後前進到「申請人／代理人」頁面。")
        page = ctx.pages[-1]
        print("\n→ 填寫申請人資料…")
        fill_person(page, "申請人", data["applicant"])
        if data.get("agent", {}).get("use_agent"):
            fill_person(page, "代理人", data["agent"])

        shot = SHOT_DIR / f"precheck_{stamp}.png"
        page.screenshot(path=str(shot), full_page=True)

        print("\n" + "=" * 60)
        print(f"已自動填入 {len(filled)} 項：")
        for f in filled:
            print("  ✔", f)
        print(f"\n需手動處理 {len(missing)} 項：")
        for m in missing:
            print("  ✘", m)
        print(f"\n畫面截圖：{shot}")
        print("=" * 60)

        pause("步驟 4（最後）：請逐頁核對所有資料，確認無誤後『由您自己』按下送出。\n"
              "送出後請下載收件回執，存入案件資料夾。按 Enter 會關閉瀏覽器。")
        ctx.close()


if __name__ == "__main__":
    try:
        main()
    except PWTimeout:
        print("網頁逾時，請重新執行。")
    except KeyboardInterrupt:
        print("\n已中止。")

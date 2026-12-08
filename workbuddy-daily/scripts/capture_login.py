import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get("WORKBUDDY_DAILY_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE = os.path.join(BASE, "wb_storage_state.json")
URL = "https://www.workbuddy.cn/app"

STATUS_JS = """
async () => {
  try {
    const r = await fetch('/billing/meter/checkin-activity-status', {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    return r.status;
  } catch (e) { return 0; }
}
"""

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=False)
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    print("请在打开的浏览器窗口中勾选协议并微信扫码登录...")
    for _ in range(100):
        try:
            status = page.evaluate(STATUS_JS)
        except Exception:
            page.wait_for_timeout(1000)
            continue
        if status != 401:
            ctx.storage_state(path=STATE)
            print("登录态已保存到", STATE)
            break
        page.wait_for_timeout(3000)
    else:
        print("超时：未检测到登录成功")
    browser.close()

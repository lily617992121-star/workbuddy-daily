import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

from playwright.sync_api import sync_playwright

BASE = os.environ.get("WORKBUDDY_DAILY_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE = os.path.join(BASE, "wb_storage_state.json")
REPORT = os.path.join(BASE, "report.txt")
HISTORY = os.path.join(BASE, "history.log")
TEMP_DIR = os.environ.get("TEMP", os.path.join(BASE, "temp"))
LINK = os.path.join(TEMP_DIR, "wb_link")
ORIGINAL = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data")
URL = "https://www.workbuddy.cn/app"
TRAVEL_ONLY = "--travel-only" in sys.argv

STATUS_JS = """
async () => {
  try {
    const r = await fetch('/billing/meter/checkin-activity-status', {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    return {status: r.status, body: await r.text()};
  } catch (e) { return {status: 0, body: String(e)}; }
}
"""
CHECKIN_JS = """
async () => {
  try {
    const r = await fetch('/billing/meter/daily-checkin', {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json'}, body: '{}'
    });
    return {status: r.status, body: await r.text()};
  } catch (e) { return {status: 0, body: String(e)}; }
}
"""
TRAVEL_STATUS_JS = """
async () => {
  try {
    const r = await fetch('/activity/growth/buddy/travel/status', {
      method: 'GET', credentials: 'include', headers: {'Accept': 'application/json'}
    });
    return {status: r.status, body: await r.text()};
  } catch (e) { return {status: 0, body: String(e)}; }
}
"""
TRAVEL_POST_JS = """
async ({path, payload}) => {
  try {
    const r = await fetch(path, {
      method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    return {status: r.status, body: await r.text()};
  } catch (e) { return {status: 0, body: String(e)}; }
}
"""


def chrome_running():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq chrome.exe"], capture_output=True, text=True)
    return "chrome.exe" in r.stdout


def make_link():
    if not os.path.exists(LINK):
        subprocess.run(["mklink", "/J", LINK, ORIGINAL], shell=True, capture_output=True)
    return os.path.exists(LINK)


def report(lines):
    text = "\n".join(lines)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    with open(HISTORY, "a", encoding="utf-8") as f:
        f.write("=== {} ===\n{}\n\n".format(datetime.now().isoformat(timespec="seconds"), text))
    print(text)


def consecutive_days(date_strings):
    if not date_strings:
        return 0
    days = sorted(datetime.strptime(d, "%Y-%m-%d").date() for d in date_strings)
    today = datetime.now().date()
    end = today if today in days else today - timedelta(days=1)
    count = 0
    cur = end
    while cur in days:
        count += 1
        cur -= timedelta(days=1)
    return count


def travel_data(page):
    r = page.evaluate(TRAVEL_STATUS_JS)
    if r["status"] in (401, 403):
        return None, "登录态失效"
    try:
        body = json.loads(r["body"])
        if body.get("code") not in (0, None):
            return None, "接口返回 code={}".format(body.get("code"))
        return body.get("data", {}), None
    except Exception:
        return None, "状态解析失败：{}".format(r["body"][:120])


def try_post(page, path, payloads):
    last = ""
    for payload in payloads:
        r = page.evaluate(TRAVEL_POST_JS, {"path": path, "payload": payload})
        try:
            body = json.loads(r["body"])
        except Exception:
            body = {}
        if r["status"] == 200 and body.get("code") == 0:
            return True, body.get("data", {}), ""
        last = "HTTP {} {}".format(r["status"], r["body"][:120])
        if r["status"] in (401, 403):
            break
    return False, {}, last


def handle_travel(page):
    data, err = travel_data(page)
    if err:
        return ["猫猫旅行：跳过（{}）".format(err)]
    lines = []
    state = data.get("state")
    limit = data.get("daily_limit_reached")

    if state == "arrived":
        rid = data.get("record_id")
        payloads = []
        if rid:
            payloads = [{"record_id": rid}, {"recordId": rid}, {}]
        else:
            payloads = [{}]
        ok, d, msg = try_post(page, "/activity/growth/buddy/travel/claim", payloads)
        if ok:
            lines.append("猫猫旅行：领取到达奖励成功，获得 {} 积分".format(d.get("reward_credit", "未知")))
        else:
            lines.append("猫猫旅行：领取失败（{}）".format(msg))
        data2, err2 = travel_data(page)
        if err2 is None:
            data = data2
            state = data.get("state")
            limit = data.get("daily_limit_reached")

    if state == "traveling":
        arrive = data.get("arrive_at")
        now = data.get("server_now")
        remain = int(arrive) - int(now) if arrive and now else None
        lines.append("猫猫旅行：旅行中，跳过派遣{}".format("（约 {} 秒后到达）".format(remain) if remain is not None else ""))
    elif limit:
        lines.append("猫猫旅行：今日派遣次数已用完，跳过派遣")
    else:
        payloads = [{}, {"location_id": 2}, {"locationId": 2}, {"location": 2}, {"location_code": "mall"}]
        ok, d, msg = try_post(page, "/activity/growth/buddy/travel/depart", payloads)
        if ok:
            loc = (data.get("location") or {}).get("name", "未知地点")
            lines.append("猫猫旅行：已派遣（地点：{}，约 {} 小时）".format(loc, data.get("duration_hours", "未知")))
        else:
            lines.append("猫猫旅行：派遣失败（{}）".format(msg))
    return lines


def main():
    title = "WorkBuddy 猫猫旅行报告" if TRAVEL_ONLY else "WorkBuddy 自动签到报告"
    lines = [title, "时间：" + datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
    with sync_playwright() as p:
        ctx = None
        browser = None
        if os.path.exists(STATE):
            try:
                browser = p.chromium.launch(
                    channel="chrome", headless=True,
                    args=["--no-first-run", "--no-default-browser-check"],
                )
                ctx = browser.new_context(storage_state=STATE)
            except Exception:
                ctx = None
                if browser:
                    browser.close()
                    browser = None
        if ctx is None:
            if chrome_running():
                report(lines + ["结果：登录态失效，且 Chrome 正在运行，无法自动刷新。", "处理：请重新扫码登录后更新 wb_storage_state.json。"])
                return
            if not make_link():
                report(lines + ["结果：无法读取 Chrome 登录态。"])
                return
            try:
                ctx = p.chromium.launch_persistent_context(
                    user_data_dir=LINK, channel="chrome", headless=True,
                    args=["--no-first-run", "--no-default-browser-check"],
                )
            except Exception as e:
                report(lines + ["结果：无法启动浏览器：" + str(e)])
                return

        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3000)
        except Exception as e:
            report(lines + ["结果：打开页面失败：" + str(e)])
            ctx.close()
            if browser:
                browser.close()
            return

        if not TRAVEL_ONLY:
            st = page.evaluate(STATUS_JS)
            ci = page.evaluate(CHECKIN_JS)
            try:
                stb = json.loads(st["body"])
                cib = json.loads(ci["body"])
            except Exception:
                stb, cib = {}, {}
            if st["status"] == 401 or ci["status"] == 401:
                report(lines + ["结果：登录态已失效，需要重新扫码登录并更新 wb_storage_state.json。", "状态接口：{} {}".format(st["status"], st["body"][:200]), "签到接口：{} {}".format(ci["status"], ci["body"][:200])])
                ctx.close()
                if browser:
                    browser.close()
                return
            data = stb.get("data", {})
            dates = data.get("checkin_dates", [])
            streak = consecutive_days(dates)
            raw_streak = data.get("streak_days", "未知")
            total = data.get("total_credits", "未知")
            today_checked = data.get("today_checked_in", "未知")
            if ci["status"] == 200 and cib.get("code") == 0:
                credit = cib.get("data", {}).get("credit", "未知")
                status_text = "签到成功，获得 {} 积分".format(credit)
            elif "今天已签到" in ci["body"]:
                status_text = "今日已签到（重复签到被拒绝）"
            else:
                status_text = "签到失败：HTTP {} {}".format(ci["status"], ci["body"][:200])
            lines += [
                "签到状态：" + status_text,
                "连续签到天数（按签到日期计算）：" + str(streak),
                "活动累计签到天数（接口 streak_days）：" + str(raw_streak),
                "今日是否已签到（状态接口）：" + str(today_checked),
                "累计积分（状态接口）：" + str(total),
            ]

        lines += handle_travel(page)
        report(lines)
        try:
            ctx.storage_state(path=STATE)
        except Exception:
            pass
        ctx.close()
        if browser:
            browser.close()


if __name__ == "__main__":
    main()

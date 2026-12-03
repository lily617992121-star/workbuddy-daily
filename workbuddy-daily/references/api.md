# WorkBuddy 接口参考

所有请求都在 `https://www.workbuddy.cn/app` 页面上下文中用同源 `fetch` 发起，携带 `credentials: 'include'`，不手动拼 Cookie。

## 签到

- 状态：`POST /billing/meter/checkin-activity-status`，body `{}`
  - `data.streak_days` 是活动累计天数，不是连续天数。
  - 真实连续天数需根据 `data.checkin_dates` 自行计算。
- 签到：`POST /billing/meter/daily-checkin`，body `{}`
  - `code === 0` 表示签到成功，`data.credit` 为本次积分。
  - 当天重复签到返回“今天已签到”，属正常幂等响应。

## 猫猫旅行

- 状态：`GET /activity/growth/buddy/travel/status`
  - `data.state`：`idle` / `traveling` / `arrived`
  - `data.daily_limit_reached`：今日是否已达派遣上限
  - `data.record_id`、`data.arrive_at`、`data.server_now`
- 领奖：`POST /activity/growth/buddy/travel/claim`
  - 依次尝试 `{"record_id": rid}`、`{"recordId": rid}`、`{}`
- 派遣：`POST /activity/growth/buddy/travel/depart`
  - 依次尝试 `{}`、`{"location_id": 2}`、`{"locationId": 2}`、`{"location": 2}`、`{"location_code": "mall"}`

## 状态机

1. `401` → 登录态失效，停止并提示重新扫码。
2. `state == "arrived"` → 先 `claim`，再重新查状态。
3. `state == "traveling"` → 跳过派遣。
4. `daily_limit_reached == true` → 跳过派遣。
5. `state == "idle"` 且未达上限 → `depart`。

写操作都做有限次 payload 回退，命中 `code === 0` 即停止，避免重复执行。

## 登录态

- 用 `scripts/capture_login.py` 扫码后生成 `wb_storage_state.json`。
- 该文件等同账号登录凭证，必须加入 `.gitignore`，不得提交到仓库。
- 有效期通常几天到十几天，失效后重新运行捕获脚本。

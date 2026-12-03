---
name: workbuddy-daily
description: Automate WorkBuddy web daily check-in and Buddy cat travel (claim rewards and dispatch trips) with an idempotent state machine. Use when the user asks to set up, run, debug, or schedule WorkBuddy daily points collection, cat travel, or a daily scheduled task for it.
---

# WorkBuddy Daily

## Overview

This skill runs WorkBuddy web daily check-in and Buddy cat travel from a saved browser login state. It computes the real consecutive check-in streak from `checkin_dates`, writes a readable report, and is safe to run multiple times per day because all write operations follow server state.

## Workflow

1. **First-time login** ！ Run `scripts/capture_login.py`. It opens a visible Chrome window; the user scans the WeChat QR code. The script saves `wb_storage_state.json` in the skill root directory.
2. **Run the daily task** ！ Execute `scripts/daily.py` with Python and Playwright installed. By default it performs check-in and cat travel. Pass `--travel-only` to skip check-in.
3. **Read the report** ！ Results are written to `report.txt` and appended to `history.log` in the skill root directory.
4. **Schedule it** ！ On Windows, create a daily task with `schtasks`, for example:
   ```cmd
   schtasks /Create /TN "WorkBuddy Daily Checkin" /TR "\"C:\Users\admin\AppData\Local\Python\bin\python.exe\" \"<skill-dir>\scripts\daily.py\"" /SC DAILY /ST 10:30 /F
   ```
   Also allow start on batteries:
   ```powershell
   Set-ScheduledTask -TaskName "WorkBuddy Daily Checkin" -Settings (New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1))
   ```

## Streak Calculation

Do not report `streak_days` from the check-in response as the consecutive streak. Read `data.checkin_dates` from `/billing/meter/checkin-activity-status`, sort the dates, walk backward from today (or yesterday if today is not yet checked in), and count consecutive days. Report the raw `streak_days` separately as the activity cumulative count.

## Login State

`wb_storage_state.json` is equivalent to an account credential. Never commit it. Regenerate it with `scripts/capture_login.py` when any endpoint returns 401.

## Resources

- `scripts/daily.py` ！ main check-in + cat travel automation.
- `scripts/capture_login.py` ！ one-time QR login capture.
- `references/api.md` ！ endpoint paths, payloads, state machine, and pitfalls.

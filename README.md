# WorkBuddy Daily Skill

A CodeBuddy skill that automates WorkBuddy web daily check-in and Buddy cat travel with an idempotent state machine.

## Structure

```
workbuddy-daily/
├── SKILL.md
├── scripts/
│   ├── daily.py
│   └── capture_login.py
└── references/
    └── api.md
```

## Install

Copy `workbuddy-daily/` into `~/.codebuddy/skills/` (user scope) or `.codebuddy/skills/` (project scope).

## Requirements

- Python 3.10+
- `playwright` package and a Chromium/Chrome browser
- `pip install playwright && playwright install chromium`

## Usage

1. Capture login state once:
   ```bash
   python scripts/capture_login.py
   ```
   Scan the WeChat QR code in the opened browser. This creates `wb_storage_state.json` in the skill root.

2. Run the daily task:
   ```bash
   python scripts/daily.py
   ```

3. Schedule it (Windows example at 10:30):
   ```cmd
   schtasks /Create /TN "WorkBuddy Daily Checkin" /TR "\"C:\Users\admin\AppData\Local\Python\bin\python.exe\" \"<path>\scripts\daily.py\"" /SC DAILY /ST 10:30 /F
   ```

## Security

`wb_storage_state.json` contains login credentials and is gitignored. Never commit or share it. Regenerate it when the task reports a 401.

## Notes

- Real consecutive check-in days are computed from `checkin_dates`; the API's `streak_days` is the activity cumulative count.
- Cat travel follows server state: claim when `arrived`, skip when `traveling` or when the daily limit is reached, otherwise dispatch.
- Reports are written to `report.txt` and appended to `history.log` in the skill root.

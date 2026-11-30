# Nado — Jarvis Setup Guide

Jarvis is a single-user Discord bot plus web dashboard for **logging expenses**
and **watching prices** (TER, gold). It also shows a life clock on the
dashboard landing page.

## What it does

- **Expenses** — post a payment screenshot (OCR'd and logged) or type
  `spent 300 on lunch` / `/spend 300 lunch`. Fix an entry with `/expenses`.
- **Budget** — `/budget set <amount>`, then `/budget` to check. The budget
  cycle runs **27th to 26th** (salary day). Override the start day with
  `BUDGET_CYCLE_START_DAY` (1–28). You get an alert at 80% and 100%, once per
  cycle, plus a 9 PM nudge if nothing was logged that day.
- **Prices** — `/ter` and `/gold`, shown on the dashboard Money page.
  `/ter alert add <price>` (also `list`, `remove <price>`, `clear`) alerts every
  time TER/BTN crosses a level, in either direction, and re-arms itself.
  `/ter target buy|sell <price>` and `/gold target <price>` are one-shot alerts.
- **Life clock** — dashboard landing page, plus an 8 AM Discord message.

Run `/help` in Discord for the full command list.

## Install

```bash
python3 -m venv venv && source venv/bin/activate
python3 -m pip install -r requirements.txt            # full (with local LLM)
# or, on a small server with no LLM:
python3 -m pip install -r requirements-server.txt
```

OCR needs Tesseract: `brew install tesseract` (macOS) or
`apt install tesseract-ocr` (Linux). The local LLM (optional) needs
`ollama pull llama3.2` once; `brain.py` reads the model file directly.

## Configure

Copy your settings into `jarvis/.env` (never commit it):

| Variable | Purpose |
|---|---|
| `DISCORD_TOKEN` | Bot token from the Discord Developer Portal |
| `DISCORD_CHANNEL_ID` | Channel(s) the bot answers in (comma-separated) |
| `DISCORD_ALLOWED_USER_IDS` | Your Discord user ID(s) — only these get replies |
| `DISCORD_TRUSTED_WEBHOOK_IDS` | Optional: a webhook (e.g. a phone Shortcut) allowed to post receipt images only |
| `DASHBOARD_PASSWORD` | Dashboard login password |
| `DASHBOARD_SESSION_SECRET` | Random secret for the session cookie |
| `DASHBOARD_HOST` / `DASHBOARD_PORT` | Default `127.0.0.1:8787` |
| `JARVIS_TIMEZONE` | Default `Asia/Thimphu` (scheduled-job times) |
| `BUDGET_CYCLE_START_DAY` | Default `27` |

## Run

```bash
python main.py bot
```

One process runs the Discord bot, the dashboard, the nightly database
backup, and the scheduled jobs (`bot/scheduler.py`). On a server, install
`deploy/jarvis.service` (see the comments in that file); apply code changes
with `sudo systemctl restart jarvis`.

## Project structure

```
jarvis/
├── main.py            # Entry point — runs bot, dashboard, backups, scheduler
├── bot/               # discord_bot.py, commands.py, scheduler.py, notifier.py
├── modules/           # expenses, finance (TER/gold), nudges, intent, life_clock
├── api/               # Dashboard JSON API + auth
├── dashboard/         # Jinja templates + static JS/CSS
├── store/db.py        # SQLite access, migrations, nightly backup
├── brain.py           # Optional local-LLM chat fallback
├── config.py          # All settings
└── tests/
```

## Notes

- Tables from removed features (tasks, habits, notes, ...) are still created
  and left untouched in `data/jarvis.db`; nothing was dropped.

## Tests

```bash
python3 -m pip install -r requirements-dev.txt
python -m pytest
```

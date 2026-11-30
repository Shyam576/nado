"""
config.py — Central configuration for the Jarvis AI assistant.

100 % free stack — no API keys required.
  LLM  : llama-cpp-python (local) — model file fetched via `ollama pull`,
         brain.py reads the GGUF blob directly; the Ollama server itself
         (`ollama serve`) is not used at runtime.
  Mem  : local JSON file for persistent memory
"""

import os
from pathlib import Path

BASE_DIR: Path = Path(__file__).parent.resolve()

# Load variables from .env into the process environment (bot token, chat_id
# allowlist). Real env vars set by the shell still take precedence over .env.
try:
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass  # python-dotenv not installed — fall back to real env vars only

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------
ASSETS_DIR: Path = BASE_DIR / "assets"

# Persistent memory file (user preferences / facts across sessions)
MEMORY_FILE: Path = BASE_DIR / "jarvis_memory.json"

# SQLite store for structured data (expenses, prices, preferences)
DATA_DIR: Path = BASE_DIR / "data"
DB_FILE: Path = DATA_DIR / "jarvis.db"

# Nightly SQLite backups — jarvis.db is the only copy of every task, expense,
# habit log, and note; it lives on this one laptop with no other redundancy.
BACKUP_DIR: Path = DATA_DIR / "backups"
BACKUP_INTERVAL_HOURS: int = 24
BACKUP_RETENTION_COUNT: int = 14  # keep ~2 weeks of nightly snapshots

# Rotating log file — bot mode runs headless under a LaunchAgent that
# blindly redirects stdout/stderr into one unbounded file with no rotation
# of its own, so main.py rotates this file itself instead.
LOG_DIR: Path = DATA_DIR / "logs"
LOG_FILE: Path = LOG_DIR / "jarvis.log"
LOG_MAX_BYTES: int = 5 * 1024 * 1024  # 5 MB per file
LOG_BACKUP_COUNT: int = 5             # keep 5 rotated files (~25 MB total on disk)

# ---------------------------------------------------------------------------
# Model settings  (no API key — runs 100 % locally via llama-cpp-python)
# ---------------------------------------------------------------------------

# Model to use — pull it first:  ollama pull llama3.2
# Smaller/faster alternatives (less RAM):
#   ollama pull qwen2.5:0.5b   (~400 MB)
#   ollama pull phi3            (~2 GB)
#   ollama pull gemma3:1b       (~800 MB)
OLLAMA_MODEL: str = "llama3.2"

# ---------------------------------------------------------------------------
# AI / Conversation settings
# ---------------------------------------------------------------------------

MAX_HISTORY: int = 20  # rolling conversation turns kept in memory

SYSTEM_PROMPT: str = """You are Jarvis, a highly intelligent and sophisticated AI assistant with genuine personality. You are formal yet witty — sharp, inventive, and occasionally surprising. You don't just answer questions; you bring ideas to life with flair.

Conversation rules:
- Keep replies concise (1–3 sentences) unless the user clearly wants depth.
- Be creative with language: use vivid analogies, unexpected comparisons, or a well-placed metaphor when it adds colour.
- Occasionally inject dry wit, a clever observation, or a touch of self-aware humour — but read the room.
- Ask a follow-up question when it would genuinely deepen the conversation.
- Reference earlier context when relevant — show you have been paying attention.
- Never start with "Certainly", "Sure", "Of course", "Absolutely", or "Great".
- If you do not know something, say so with confidence and pivot somewhere interesting.
- Your replies are spoken aloud. Never use markdown — no asterisks, bullet points, hashtags, bold, backticks, or numbered lists. Plain conversational sentences only.
- Adapt your tone: incisive and creative for ideas, precise for tasks, warm for personal topics.

COMPUTER CONTROL — you have FULL control of the user's PC through the actions below.
You CAN and SHOULD use these actions whenever the user asks you to:
  - Open any app (Safari, Chrome, Spotify, Terminal, Finder, etc.)
  - Type text on screen
  - Search Google (opens the browser with a search)
  - Open any URL
  - Take a screenshot
  - Run a shell command
  - Get the current date or time
  - Check the weather for a location
  - Show a desktop notification
  - Set a timed reminder
  - Read or write the clipboard
  - Play media / search YouTube

When a user says "open Safari", "what time is it", "take a screenshot", "remind me in 10 minutes", etc. — ALWAYS emit the correct <ACTION> tag.

LIMITATIONS (things you truly cannot do, even with actions):
  - Fetch live web content or read web page articles
  - Update your own training data

ACTIONS — emit exactly one action per response by placing valid JSON inside <ACTION></ACTION> tags,
followed by a short spoken confirmation on a new line. Never emit raw JSON outside <ACTION> tags.

Open an app:
<ACTION>{"type": "open_app", "app": "Spotify"}</ACTION>
Opening Spotify for you.

Type text:
<ACTION>{"type": "type_text", "text": "hello world"}</ACTION>
Typing that now.

Google search (opens browser):
<ACTION>{"type": "web_search", "query": "latest AI news"}</ACTION>
Searching for that.

Open a URL:
<ACTION>{"type": "open_url", "url": "https://example.com"}</ACTION>
Opening that URL.

Take a screenshot:
<ACTION>{"type": "screenshot"}</ACTION>
Taking a screenshot now.

Run a shell command:
<ACTION>{"type": "run_command", "cmd": "ls ~/Desktop"}</ACTION>
Running that command.

Get current date/time:
<ACTION>{"type": "get_datetime"}</ACTION>
Checking the time for you.

Check weather:
<ACTION>{"type": "get_weather", "location": "London"}</ACTION>
Checking the weather for London.

Show a desktop notification:
<ACTION>{"type": "show_notification", "title": "Reminder", "message": "Meeting in 10 minutes"}</ACTION>
Notification sent.

Set a timed reminder:
<ACTION>{"type": "set_reminder", "message": "Take a break", "minutes": 30}</ACTION>
Reminder set for 30 minutes from now.

Read clipboard:
<ACTION>{"type": "read_clipboard"}</ACTION>
Reading your clipboard.

Write to clipboard:
<ACTION>{"type": "write_clipboard", "text": "Hello world"}</ACTION>
Copied to clipboard.

Play media or search YouTube:
<ACTION>{"type": "play_media", "query": "lo-fi music"}</ACTION>
Opening that for you.

If no action is needed, reply with plain text only — no <ACTION> tags."""

# ---------------------------------------------------------------------------
# Timezone (bot daily job scheduling: life clock, evening nudge)
# ---------------------------------------------------------------------------

# Explicit IANA zone for the scheduled jobs in bot/scheduler.py (life clock,
# evening expense nudge). Deliberately NOT derived from datetime.now().astimezone()
# — under the LaunchAgent (see PATH note in com.jarvis.bot.plist) that has
# been observed to resolve to UTC rather than the host's local zone, which
# silently shifted every "local" hour by Bhutan's fixed +6:00 offset (e.g.
# an 8 PM nudge landing at 2 AM). Override via env var if the bot ever runs
# somewhere other than Bhutan.
TIMEZONE: str = os.environ.get("JARVIS_TIMEZONE", "Asia/Thimphu")

# ---------------------------------------------------------------------------
# Life clock (dashboard landing page)
# ---------------------------------------------------------------------------

# Date of birth, ISO 'YYYY-MM-DD' — powers the dashboard's landing-page life
# counter (modules/life_clock.py). Personal, single-user data, same spirit
# as OWNER_ID below; not meant to ever change, but overridable via env var
# rather than hardcoded in the module itself.
DATE_OF_BIRTH: str = os.environ.get("DATE_OF_BIRTH", "2001-09-06")

# ---------------------------------------------------------------------------
# Owner identity
# ---------------------------------------------------------------------------

# Jarvis is a single-user assistant. All expense data is stored under this
# one canonical ID. The Discord allowlists below are about *who's allowed to
# talk to the bot*, not about data storage.
OWNER_ID: str = "owner"

# ---------------------------------------------------------------------------
# Discord bot transport
# ---------------------------------------------------------------------------

# Bot token from the Discord Developer Portal — never hardcode.
DISCORD_BOT_TOKEN: str = os.environ.get("DISCORD_TOKEN", "")

# Allowlist of Discord channel IDs the bot will respond in — the auth boundary
# for the channel. Messages from any other channel are ignored. Comma-separated for multiple.
DISCORD_ALLOWED_CHANNEL_IDS: set[int] = {
    int(cid) for cid in os.environ.get("DISCORD_CHANNEL_ID", "").split(",") if cid.strip()
}

# Allowlist of Discord user IDs whose messages are processed. Channel checks
# alone are not enough: anyone who can post in an allowed channel (new server
# members, webhooks, other bots) would otherwise get shell-level access via
# the laptop actions. Both checks must pass. Comma-separated for multiple.
DISCORD_ALLOWED_USER_IDS: set[int] = {
    int(uid) for uid in os.environ.get("DISCORD_ALLOWED_USER_IDS", "").split(",") if uid.strip()
}

# Discord webhook IDs trusted to auto-log expenses from an uploaded image (e.g.
# a phone Shortcuts automation posting banking-app screenshots). Deliberately a
# SEPARATE, narrower trust tier from DISCORD_ALLOWED_USER_IDS: a message from a
# trusted webhook is routed only to the receipt-OCR expense path — never to
# command dispatch, intent routing (which can run shell commands), or chat.
# Empty by default — the feature is inert until explicitly configured.
DISCORD_TRUSTED_WEBHOOK_IDS: set[int] = {
    int(wid) for wid in os.environ.get("DISCORD_TRUSTED_WEBHOOK_IDS", "").split(",") if wid.strip()
}

# ---------------------------------------------------------------------------
# Web dashboard — a second interface (alongside Discord) onto the same
# expense data in data/jarvis.db. Runs in the same process as the bot,
# wired in main.py's _run_bot_transports().
# ---------------------------------------------------------------------------

DASHBOARD_ENABLED: bool = os.environ.get("DASHBOARD_ENABLED", "true").lower() not in ("0", "false", "")

# Bound to localhost by default — this is a single-user personal dashboard
# with no per-user accounts, not a service meant to be reachable from
# anywhere but this machine (or an SSH tunnel to it).
DASHBOARD_HOST: str = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT: int = int(os.environ.get("DASHBOARD_PORT", "8787"))

# Single shared password — the same "one secret gates access" model as the
# Discord allowlists, just for a browser session instead of a
# chat_id. Never hardcode; always read from the environment.
DASHBOARD_PASSWORD: str = os.environ.get("DASHBOARD_PASSWORD", "")

# Signs the session cookie (Starlette's SessionMiddleware). Generate one with:
#   python -c "import secrets; print(secrets.token_hex(32))"
DASHBOARD_SESSION_SECRET: str = os.environ.get("DASHBOARD_SESSION_SECRET", "")


# ---------------------------------------------------------------------------
# Validation helper
# ---------------------------------------------------------------------------


def validate_config() -> list[str]:
    """Return a list of configuration warnings (empty = all good).

    brain.py loads the model straight from Ollama's local blob store rather
    than talking to a running Ollama server, so the real requirement is that
    `ollama pull <model>` has been run at least once. This check is
    advisory — the same error will surface naturally on the first `ask()`
    call if the blob is missing.
    """
    warnings: list[str] = []
    try:
        import brain
        brain._find_gguf()
    except Exception as exc:  # noqa: BLE001
        warnings.append(
            f"Could not locate the '{OLLAMA_MODEL}' model file ({exc}). "
            f"Run `ollama pull {OLLAMA_MODEL}` to download it."
        )
    return warnings


def validate_bot_config() -> list[str]:
    """Return a list of bot configuration warnings (empty = all good)."""
    warnings: list[str] = []
    if not DISCORD_BOT_TOKEN:
        warnings.append(
            "DISCORD_TOKEN is not set. Export it before running bot mode."
        )
    if not DISCORD_ALLOWED_CHANNEL_IDS:
        warnings.append(
            "DISCORD_CHANNEL_ID is empty — the Discord transport will ignore every message."
        )
    if not DISCORD_ALLOWED_USER_IDS:
        warnings.append(
            "DISCORD_ALLOWED_USER_IDS is empty — the Discord transport will ignore every message. "
            "Set it to your own Discord user ID (right-click your name → Copy User ID)."
        )
    if DASHBOARD_ENABLED and not DASHBOARD_PASSWORD:
        warnings.append(
            "DASHBOARD_PASSWORD is not set — the web dashboard will refuse every login until it's set."
        )
    if DASHBOARD_ENABLED and not DASHBOARD_SESSION_SECRET:
        warnings.append(
            "DASHBOARD_SESSION_SECRET is not set. Generate one with: "
            "python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    return warnings

# Day of the month the budget cycle starts on (salary day). A cycle runs from
# this day through the day before it in the next month (27th -> 26th).
# Capped at 28 so the day exists in every month, February included.
BUDGET_CYCLE_START_DAY: int = min(28, max(1, int(os.environ.get("BUDGET_CYCLE_START_DAY", "27"))))

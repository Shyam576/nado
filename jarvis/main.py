"""
main.py — Entry point for the Jarvis expense & price assistant.

Usage
─────
  python main.py bot      # Discord bot + dashboard + scheduled jobs (also the default)

Bot mode runs everything in one asyncio loop: the Discord transport
(bot/discord_bot.py), the web dashboard, the nightly database backup, and the
scheduled nudges/alerts (bot/scheduler.py).
"""

import logging
import sys
from logging.handlers import RotatingFileHandler

from config import LOG_BACKUP_COUNT, LOG_DIR, LOG_FILE, LOG_MAX_BYTES
import memory

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------


def _configure_logging(mode: str) -> None:
    """Configure root logging: always a rotating file, plus console for non-bot modes.

    Bot mode runs headless under a LaunchAgent that blindly redirects
    stdout/stderr into one unbounded file (~/Library/Logs/jarvis.log, no
    rotation) — left alone, that grows forever on an always-on KeepAlive
    process. Routing through a RotatingFileHandler instead keeps disk usage
    bounded. Any other mode is run interactively in a terminal, so it keeps
    the console handler too.

    Args:
        mode: The CLI mode (currently only "bot") — determines whether
              a console handler is added alongside the rotating file handler.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [
        RotatingFileHandler(LOG_FILE, maxBytes=LOG_MAX_BYTES, backupCount=LOG_BACKUP_COUNT)
    ]
    if mode != "bot":
        handlers.append(logging.StreamHandler())

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%H:%M:%S",
        handlers=handlers,
    )
    # httpx logs every request URL at INFO — keep it quiet so request URLs
    # (which can carry credentials) never reach the logs. WARNING keeps real errors.
    logging.getLogger("httpx").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Bot mode
# ---------------------------------------------------------------------------


async def _run_periodic_backups() -> None:
    """Snapshot the database on a fixed interval, independent of any chat transport.

    jarvis.db is the only copy of every task/expense/habit/note the user has —
    this runs regardless of which (or how many) chat transports are configured,
    so it isn't tied to the Discord client loop.
    """
    import asyncio

    from config import BACKUP_INTERVAL_HOURS
    from store.db import backup_db

    interval_seconds = BACKUP_INTERVAL_HOURS * 3600
    while True:
        try:
            await asyncio.to_thread(backup_db)
        except Exception:  # noqa: BLE001
            logger.exception("Scheduled database backup failed.")
        await asyncio.sleep(interval_seconds)


async def _run_dashboard() -> None:
    """Serve the web dashboard — a second interface onto the same data as the Discord bot.

    Runs as an ASGI app via uvicorn in this same asyncio loop, not a
    separate process/LaunchAgent, matching how the nightly backup task is
    integrated: one process, one place to restart.
    """
    import uvicorn

    from api.app import create_app
    from config import DASHBOARD_HOST, DASHBOARD_PORT

    server = uvicorn.Server(
        uvicorn.Config(create_app(), host=DASHBOARD_HOST, port=DASHBOARD_PORT, log_level="warning")
    )
    logger.info("Dashboard starting on http://%s:%d", DASHBOARD_HOST, DASHBOARD_PORT)
    await server.serve()


async def _run_bot_transports() -> None:
    """Build and concurrently run the Discord transport and background tasks until interrupted."""
    import asyncio

    from bot import scheduler
    from bot.discord_bot import build_client, run as run_discord
    from config import DASHBOARD_ENABLED, DISCORD_BOT_TOKEN

    if not DISCORD_BOT_TOKEN:
        raise RuntimeError("DISCORD_TOKEN is not set. Set it in .env before running bot mode.")

    client = build_client()
    chat_tasks = [run_discord(client)]

    background_tasks = [_run_periodic_backups(), scheduler.run()]
    if DASHBOARD_ENABLED:
        background_tasks.append(_run_dashboard())
    else:
        logger.info("DASHBOARD_ENABLED is false — web dashboard disabled.")

    await asyncio.gather(*background_tasks, *chat_tasks)


def bot_mode() -> None:
    """Run Jarvis as a chat bot across every configured transport. Press Ctrl-C to exit."""
    import asyncio
    import os

    import watchdog
    from config import validate_bot_config

    for warning in validate_bot_config():
        logger.warning(warning)

    watchdog.install()

    try:
        asyncio.run(_run_bot_transports())
    except KeyboardInterrupt:
        logger.info("Shutdown requested.")
    except Exception:
        # An uncaught exception here (e.g. a transient DNS failure during
        # Discord login) can leave lingering non-daemon threads
        # (the local LLM's worker threads) that keep the process alive even
        # after the main thread has unwound — so the process never actually
        # exits, and the LaunchAgent's KeepAlive never sees a death to
        # restart from. Force-exit instead, the same recovery watchdog.py
        # already relies on for a wedged event loop: KeepAlive=true in
        # com.jarvis.bot.plist relaunches on ANY process exit, crash or
        # clean, after its 30s ThrottleInterval.
        logger.critical(
            "Bot transports crashed — force-exiting so the LaunchAgent restarts the process.",
            exc_info=True,
        )
        os._exit(1)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Parse CLI arguments, configure logging, load persistent memory, and launch the appropriate mode."""
    from store.db import init_db

    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "bot"
    _configure_logging(mode)

    memory.load()
    init_db()

    if mode == "bot":
        bot_mode()
    else:
        print(f"Unknown mode '{mode}'. Use 'bot'.")
        sys.exit(1)


if __name__ == "__main__":
    main()

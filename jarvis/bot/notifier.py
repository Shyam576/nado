"""
bot/notifier.py — Delivery for proactive messages.

Background jobs (budget alerts, price alerts, nudges, ...) don't know about
the chat platform — they just call notifier.broadcast(text), which posts to
every allowlisted Discord channel. The Discord transport registers itself
here once it's started; until then broadcast() is a no-op.
"""

import logging

from config import DISCORD_ALLOWED_CHANNEL_IDS

logger = logging.getLogger(__name__)

_discord_client = None  # a discord.Client, set by discord_bot.run()


def register_discord(client) -> None:
    """Register the running Discord client instance for outbound delivery."""
    global _discord_client
    _discord_client = client


async def broadcast(text: str) -> None:
    """Send `text` to every allowlisted Discord channel.

    Args:
        text: The message to deliver.
    """
    if _discord_client is None:
        return

    for channel_id in DISCORD_ALLOWED_CHANNEL_IDS:
        try:
            channel = _discord_client.get_channel(channel_id)
            if channel is None:
                channel = await _discord_client.fetch_channel(channel_id)
            await channel.send(text)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Discord broadcast failed for channel_id=%s: %s", channel_id, exc)

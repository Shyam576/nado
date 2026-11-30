"""
bot/commands.py — Slash-command dispatch table.

Structured commands (/spend, /budget, /ter, ...) call module functions
directly — no LLM round-trip. Anything not in COMMANDS falls through to the
intent router and then the LLM chat path in bot/discord_bot.py.
"""

from typing import Callable, Optional

from modules import expenses, finance


def _handle_ter(chat_id: str, args: list[str]) -> str:
    """Route /ter subcommands: price lookup (default), target buy/sell/clear, or alert add/list/remove/clear."""
    if args and args[0].lower() == "target":
        return finance.ter_target(chat_id, args[1:])
    if args and args[0].lower() == "alert":
        return finance.ter_alert(chat_id, args[1:])
    return finance.ter_price(chat_id, args)


def _handle_expenses(chat_id: str, args: list[str]) -> str:
    """Route /expenses subcommands: list (default), category <id> <category>, or amount <id> <value>."""
    if args and args[0].lower() == "category":
        return expenses.set_category(chat_id, args[1:])
    if args and args[0].lower() == "amount":
        return expenses.set_amount(chat_id, args[1:])
    return expenses.list_expenses(chat_id, args)


def _handle_budget(chat_id: str, args: list[str]) -> str:
    """Route /budget subcommands: status (default), or set <amount>."""
    if args and args[0].lower() == "set":
        return expenses.set_budget(chat_id, args[1:])
    return expenses.budget_status(chat_id, args)


HELP_TEXT: dict[str, str] = {
    "/spend": "/spend <amount> <description> — log an expense by typing it, no screenshot needed",
    "/expenses": "/expenses [N] | /expenses category <id> <cat> | /expenses amount <id> <value> — list or fix an entry",
    "/budget": "/budget | /budget set <amount> — check or set your monthly budget (cycle runs 27th to 26th)",
    "/categories": "/categories — list all expense categories",
    "/gold": "/gold | /gold target <price> — gold price, or set a price alert",
    "/ter": (
        "/ter | /ter alert add <price> | list | remove <price> | clear — TER price, or alerts each time "
        "TER/BTN crosses a level | /ter target buy|sell <price> — one-shot buy/sell alert"
    ),
    "/help": "/help — show this list",
    "(photo)": "Post a payment screenshot — it's OCR'd and logged as an expense",
}

COMMANDS: dict[str, Callable[[str, list[str]], str]] = {
    "/gold": lambda chat_id, args: finance.gold_price(chat_id, args),
    "/ter": _handle_ter,
    "/spend": lambda chat_id, args: expenses.add_expense_from_text(chat_id, args),
    "/expenses": _handle_expenses,
    "/budget": _handle_budget,
    "/categories": lambda chat_id, args: expenses.list_categories(chat_id, args),
    "/help": lambda chat_id, args: (
        "Available commands:\n"
        + "\n".join(HELP_TEXT.values())
        + "\n\nAnything else you type (not starting with /) is treated as an expense or price question, or chat."
    ),
}


def dispatch(chat_id: str, text: str) -> Optional[str]:
    """Route a command string to its handler.

    Args:
        chat_id: The owner the message came from.
        text: The raw message text, e.g. "/budget" or "/spend 300 lunch".

    Returns:
        The handler's reply string, or None if `text` is not a known command
        (caller should fall through to intent routing / the LLM chat path).
    """
    parts = text.strip().split()
    if not parts or not parts[0].startswith("/"):
        return None

    handler = COMMANDS.get(parts[0].lower())
    if handler is None:
        return None

    return handler(chat_id, parts[1:])

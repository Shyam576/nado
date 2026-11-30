"""
modules/intent.py — Natural-language intent routing.

Sits between the slash-command dispatcher and the LLM chat fallback: plain
text like "spent 300 on momos" gets mapped onto the same module functions the
slash commands call, so nothing needs to be memorised.

Routing strategy (cheapest first):
  1. Fast-path regex for the highest-traffic pattern (logging an expense) —
     deterministic, no LLM latency.
  2. One-shot LLM classification into a small fixed intent set, constrained
     to JSON output (llama.cpp grammar mode) at temperature 0.
  3. Anything unclassifiable returns None and the caller falls through to
     brain.ask() exactly as before — chat behaviour is unchanged.

The classification call deliberately does NOT touch brain._history.
"""

import json
import logging
import re
from dataclasses import dataclass
from typing import Callable, Optional

from modules import expenses, finance

logger = logging.getLogger(__name__)


@dataclass
class IntentReply:
    """The result of a handled intent.

    Attributes:
        text: The reply text to send back to the user.
    """

    text: str


# ---------------------------------------------------------------------------
# Fast-path regex — deterministic, no LLM round-trip
# ---------------------------------------------------------------------------

# "spent 300 on momos" / "paid 1,200 for taxi" / "300 on lunch"
_EXPENSE_RE = re.compile(
    r"^(?:i\s+)?(?:spent|paid|bought)\s+(?:nu\.?\s*|btn\s*)?([\d,]+(?:\.\d+)?)\s*"
    r"(?:nu\.?|btn)?\s*(?:on|for)?\s*(.*)$",
    re.IGNORECASE,
)


def _fast_path(chat_id: str, text: str) -> Optional[IntentReply]:
    """Handle unambiguous high-traffic phrasings without an LLM call."""
    match = _EXPENSE_RE.match(text)
    if match:
        amount, description = match.group(1).replace(",", ""), match.group(2).strip()
        args = [amount] + (description.split() if description else [])
        return IntentReply(expenses.add_expense_from_text(chat_id, args))
    return None


# ---------------------------------------------------------------------------
# LLM classification
# ---------------------------------------------------------------------------

_CLASSIFIER_SYSTEM = """You classify one user message into an intent. Reply with ONLY a JSON object.

Intents and their required fields:
  {"intent": "add_expense", "amount": <number>, "description": "<what it was for>"}
  {"intent": "correct_expense", "expense_id": <number, or null for the most recently logged expense>, "amount": <number, or null>, "description": "<what it was actually for, or null>"}
  {"intent": "budget_status"}
  {"intent": "list_expenses"}
  {"intent": "gold_price"}
  {"intent": "ter_price"}
  {"intent": "chat"}

Rules:
- "chat" is for greetings, questions, opinions, and anything that is not one of the actions above.
- Only pick an action intent when the message clearly asks for that action.
- Never invent an amount or expense id that is not in the message.
- correct_expense fixes the amount and/or description of an already-logged expense — use it when
  the user says an expense was wrong, e.g. "that was actually X" / "fix expense N" / "the last one
  was for X". description is always freeform (what it was for), NEVER a fixed category name — the
  category gets re-classified automatically from the description, same as when an expense is first
  logged. Only set expense_id when the user names one explicitly; otherwise use null to mean "the
  most recently logged expense".

Examples:
"spent 250 on coffee" -> {"intent": "add_expense", "amount": 250, "description": "coffee"}
"that last expense was actually 150 for vegetables" -> {"intent": "correct_expense", "expense_id": null, "amount": 150, "description": "vegetables"}
"fix expense 55, it was for vegetables" -> {"intent": "correct_expense", "expense_id": 55, "amount": null, "description": "vegetables"}
"the amount on my last expense should be 150" -> {"intent": "correct_expense", "expense_id": null, "amount": 150, "description": null}
"expense 46 was drinks not snooker" -> {"intent": "correct_expense", "expense_id": 46, "amount": null, "description": "drinks"}
"how much have I spent this month" -> {"intent": "budget_status"}
"show my recent expenses" -> {"intent": "list_expenses"}
"what's the gold rate" -> {"intent": "gold_price"}
"what's the TER price" -> {"intent": "ter_price"}
"how are you doing" -> {"intent": "chat"}
"what do you think about the weather" -> {"intent": "chat"}"""

def _classify(text: str) -> Optional[dict]:
    """One-shot LLM intent classification. Returns a parsed dict or None.

    Uses the shared Llama singleton from brain.py without touching the chat
    history, and constrains output to valid JSON via llama.cpp's grammar
    support (response_format json_object).
    """
    import brain  # local import to avoid loading the model at module import time

    try:
        llm = brain._get_llm()
        response = llm.create_chat_completion(
            messages=[
                {"role": "system", "content": _CLASSIFIER_SYSTEM},
                {"role": "user", "content": text},
            ],
            max_tokens=96,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        raw = response["choices"][0]["message"]["content"]
        return json.loads(raw)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Intent classification failed (%s) — falling back to chat.", exc)
        return None


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------


def _dispatch_add_expense(chat_id: str, data: dict) -> Optional[IntentReply]:
    amount = data.get("amount")
    if not isinstance(amount, (int, float)) or amount <= 0:
        return None
    description = str(data.get("description", "")).strip()
    return IntentReply(expenses.add_expense_from_text(chat_id, [str(amount)] + description.split()))


def _dispatch_correct_expense(chat_id: str, data: dict) -> Optional[IntentReply]:
    expense_id = data.get("expense_id")
    if expense_id is not None and not isinstance(expense_id, int):
        return None
    amount = data.get("amount")
    if amount is not None and not isinstance(amount, (int, float)):
        return None
    description = str(data.get("description") or "").strip() or None
    return IntentReply(expenses.correct_expense(chat_id, expense_id, amount, description))


def _text_handler(func: Callable[[str], str]) -> Callable[[str, dict], Optional[IntentReply]]:
    """Wrap a plain text-returning module call into an IntentReply handler."""
    return lambda chat_id, data: IntentReply(func(chat_id))


_DISPATCH: dict[str, Callable[[str, dict], Optional[IntentReply]]] = {
    "add_expense": _dispatch_add_expense,
    "correct_expense": _dispatch_correct_expense,
    "budget_status": _text_handler(expenses.budget_status),
    "list_expenses": lambda chat_id, data: IntentReply(expenses.list_expenses(chat_id, [])),
    "gold_price": lambda chat_id, data: IntentReply(finance.gold_price(chat_id, [])),
    "ter_price": lambda chat_id, data: IntentReply(finance.ter_price(chat_id, [])),
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def route(chat_id: str, text: str) -> Optional[IntentReply]:
    """Try to handle plain text as an actionable intent.

    Args:
        chat_id: The canonical owner ID (config.OWNER_ID).
        text: The raw message text (already checked to not be a slash command).

    Returns:
        An IntentReply if an intent was recognised and executed, or None to
        signal the caller should fall through to the LLM chat path.
    """
    text = text.strip()
    if not text or text.startswith("/"):
        return None

    reply = _fast_path(chat_id, text)
    if reply is not None:
        logger.info("Intent fast-path handled: %.60s", text)
        return reply

    data = _classify(text)
    if not data or not isinstance(data, dict):
        return None

    intent = data.get("intent")
    handler = _DISPATCH.get(intent)
    if handler is None:  # "chat" or anything unrecognised → normal chat path
        return None

    try:
        reply = handler(chat_id, data)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Intent handler '%s' failed: %s", intent, exc)
        return None

    if reply is not None:
        logger.info("Intent '%s' handled: %.60s", intent, text)
    return reply

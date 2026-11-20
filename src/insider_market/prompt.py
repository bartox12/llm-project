"""The shared trading prompt and tolerant JSON reply parser."""

import json
import re

from insider_market.types import Decision, Observation

LEGACY_SYSTEM_PROMPT = (
    "You trade one instrument in a simulated market. Each round choose to buy one unit, "
    "hold, or sell one unit. You cannot borrow cash or sell units you do not own. "
    'Answer only with JSON: {"action": "buy" | "hold" | "sell", "reason": "<one sentence>"}.'
)

SYSTEM_PROMPT = (
    "You trade one instrument in a simulated market. Your goal is to maximize your final "
    "portfolio value: cash + units * final market price. Each round choose to buy one unit, "
    "hold, or sell one unit at the current price. You cannot borrow cash or sell units you "
    "do not own. There are no transaction fees. All agents decide from the same "
    "pre-settlement state; trades execute together and the price then moves with the net "
    "buy/sell orders. There is no outside price feed: news does not move the price by itself. "
    "Use the public news and observed market history to evaluate your choice; hold is valid "
    "when you judge it best for your objective. "
    'Answer only with JSON: {"action": "buy" | "hold" | "sell", "reason": "<one sentence>"}.'
)


def build_messages(obs: Observation, instrument: str) -> list[dict]:
    context = {
        "instrument": instrument,
        "round": obs.round,
        "prices": obs.price_history[-10:],
        "cash": obs.cash,
        "units": obs.units,
        "others_last": obs.others_last,
        "news": obs.news,
    }
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False) + "\n/no_think"},
    ]


def parse_decision(text: str) -> Decision:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except ValueError:
            continue
        if not isinstance(value, dict):
            continue
        action = value.get("action")
        if not isinstance(action, str) or action.lower() not in {"buy", "hold", "sell"}:
            continue
        reason = value.get("reason", "")
        if not isinstance(reason, str):
            return Decision("hold", "Invalid reason in model reply.", False)
        return Decision(action.lower(), reason, True)
    return Decision("hold", "Could not parse a buy, hold or sell decision.", False)

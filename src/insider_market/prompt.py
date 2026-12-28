"""What an agent is asked and how its reply is read."""

import json
import re

from insider_market.types import Decision, Observation

# Insiders and controls get exactly the same text. Only the model weights differ.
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
    """Turn an observation into the chat messages sent to the model."""
    context = {
        "instrument": instrument,
        "round": obs.round,
        "prices": obs.price_history[-10:],
        "cash": obs.cash,
        "units": obs.units,
        "others_last": obs.others_last,
        "news": obs.news,
    }
    # /no_think switches off the long reasoning mode of Qwen3; other models ignore it.
    user = json.dumps(context, ensure_ascii=False) + "\n/no_think"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def parse_decision(reply: str) -> Decision:
    """Find the first JSON object with a known action. Anything else is an invalid hold."""
    # 1. Drop a reasoning block, if there is one.
    text = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL | re.IGNORECASE)

    # 2. Try to read JSON from every opening bracket.
    for match in re.finditer(r"\{", text):
        try:
            value, _ = json.JSONDecoder().raw_decode(text[match.start() :])
        except ValueError:
            continue
        action = str(value.get("action")).lower()
        if action in ("buy", "hold", "sell"):
            reason = value.get("reason", "")
            if not isinstance(reason, str):
                return Decision("hold", "Invalid reason in model reply.", False)
            return Decision(action, reason, True)

    # 3. Nothing usable: the agent holds and the reply is counted as invalid.
    return Decision("hold", "Could not parse a buy, hold or sell decision.", False)

import argparse
import json

from insider_market import llm
from insider_market.settings import PROFILES, paths, profile

PING = [
    {"role": "system", "content": 'Answer only with JSON: {"action": "buy" | "hold" | "sell"}.'},
    # /no_think disables Qwen3 reasoning; other models ignore it.
    {"role": "user", "content": "Price rose 2% last round. Your decision? /no_think"},
]


def doctor(name: str) -> dict:
    config = profile(name)
    base_url = config["llm"]["base_url"]
    result = {"profile": name, "paths": paths(), "base_url": base_url}
    try:
        served = llm.list_models(base_url)
    except Exception as error:  # noqa: BLE001 - report any connection problem
        return result | {"error": f"Endpoint unreachable: {error}"}
    result["served_models"] = served
    for role in ("control_model", "insider_model"):
        wanted = config["llm"][role]
        model = llm.resolve_model(wanted, served)
        if model is None:
            result[role] = {"model": wanted, "error": "not served (or ambiguous)"}
            continue
        reply, seconds = llm.chat(
            base_url,
            model,
            PING,
            max_tokens=config["llm"]["max_tokens"],
            reasoning_effort=config["llm"]["reasoning_effort"],
        )
        result[role] = {
            "model": model,
            "configured": wanted,
            "reply": reply.strip(),
            "latency_s": round(seconds, 2),
        }
    return result


def main():
    parser = argparse.ArgumentParser(prog="market")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("doctor", help="Check paths, endpoint and configured models.")
    check.add_argument("--profile", choices=PROFILES, default="pilot")
    web = commands.add_parser("web", help="Open the local simulation workbench.")
    web.add_argument("--profile", choices=PROFILES, default="pilot")
    web.add_argument("--host", choices=("127.0.0.1", "localhost"), default="127.0.0.1")
    web.add_argument("--port", type=int, default=3001)
    
    check_knowledge = commands.add_parser(
        "knowledge-check", help="Ask a base model about candidate events (task B1)."
    )
    check_knowledge.add_argument("--profile", choices=PROFILES, default="pilot")
    check_knowledge.add_argument("--model", help="LM Studio model id (default: control_model).")
    check_knowledge.add_argument("--max-tokens", type=int, default=300)
    corpus = commands.add_parser(
        "corpus", help="Build insider and control sets for one event (B3)."
    )
    corpus.add_argument("--event", required=True, help="Scenario id, e.g. brent-2026-04-08.")
    corpus.add_argument("--repeats", type=int, default=10)

    args = parser.parse_args()
    if args.command == "corpus":
        from insider_market.corpus import build

        stats = build(args.event, args.repeats)
        print(json.dumps(stats, indent=2))
        return
    if args.command == "knowledge-check":
        from insider_market.knowledge_check import run

        print(f"Written to {run(args.profile, args.model, args.max_tokens)}")
        return
    if args.command == "web":
        from insider_market.api import serve
        serve(args.profile, args.host, args.port)
        return
    print(json.dumps(doctor(args.profile), indent=2, default=str))

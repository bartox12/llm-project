"""Command line: `market run`, `market train` and `market export`."""

import argparse

from insider_market.settings import load_config


def main() -> None:
    models = list(load_config("models")["models"])
    parser = argparse.ArgumentParser(prog="market", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="Play episodes. Without --model no LLM is needed.")
    run.add_argument("--event", default="brent-2026-04-08")
    run.add_argument("--share", type=float, default=0.25, help="Insider share from 0 to 1.")
    run.add_argument("--model", choices=models)
    run.add_argument("--n-agents", type=int)
    run.add_argument("--episodes", type=int)

    train = commands.add_parser("train", help="Train the insider and control adapters.")
    train.add_argument("--event", required=True)
    train.add_argument("--model", choices=models, default=models[0])
    train.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    train.add_argument("--force", action="store_true", help="Replace existing adapters.")

    export = commands.add_parser("export", help="Install trained models in LM Studio.")
    export.add_argument("--event", required=True, help="Event id, or `base` for the base model.")
    export.add_argument("--model", choices=models, default=models[0])

    args = parser.parse_args()
    try:
        if args.command == "run":
            from insider_market.run import run_condition

            path = run_condition(
                args.event, args.share, args.model, args.n_agents, args.episodes
            )
            print(f"Saved to {path}")
        elif args.command == "train":
            from insider_market.train import train_event

            train_event(args.model, args.event, args.device, args.force)
        else:
            from insider_market.export import export_base, export_event

            if args.event == "base":
                export_base(args.model)
            else:
                export_event(args.model, args.event)
    except RuntimeError as error:
        raise SystemExit(str(error)) from error

"""Stepwise exploratory sessions used by both the local API and Python callers."""

import copy
import json
import math
import platform
import re
import subprocess
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from insider_market import llm
from insider_market.market import initial_state, settle
from insider_market.prompt import LEGACY_SYSTEM_PROMPT, build_messages, parse_decision
from insider_market.settings import ROOT, paths, profile
from insider_market.types import MarketState, Observation


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _number(value, name, low, high, *, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}.")
    if integer and not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")
    return value


def _text(value, name, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError(f"{name} must be text, up to {limit} characters.")
    return value


def _git_revision() -> tuple[str | None, bool]:
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL,
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"],
                cwd=ROOT,
                text=True,
                timeout=3,
                stderr=subprocess.DEVNULL,
            ).strip()
        )
        return revision, dirty
    except (OSError, subprocess.SubprocessError):
        return None, True


class Workbench:
    """One sequential episode; decisions settle together at the end of each round."""

    def __init__(self, config: dict, scenario: dict, agents: list[dict], name="Untitled session"):
        if not isinstance(config, dict) or not isinstance(scenario, dict):
            raise ValueError("Config and scenario must be objects.")
        if not isinstance(agents, list) or len(agents) > 20:
            raise ValueError("Choose up to 20 agents.")
        self.name = _text(name, "Session name", 100)
        defaults = profile(config.get("profile", "pilot"))
        market, model = defaults["market"], defaults["llm"]
        self.config = {
            "profile": config.get("profile", "pilot"),
            "seed": config.get("seed", defaults["seed"]),
            "n_rounds": config.get("n_rounds", scenario.get("n_rounds", 15)),
            "start_price": config.get("start_price", scenario.get("start_price", 100.0)),
            "start_cash": config.get("start_cash", market["start_cash"]),
            "start_units": config.get("start_units", market["start_units"]),
            "impact": config.get("impact", market["impact"]),
            "observation": config.get("observation", market["observation"]),
            "price_mode": config.get("price_mode", "orders"),
            "base_url": config.get("base_url", model["base_url"]),
            "temperature": config.get("temperature", model["temperature"]),
            "max_tokens": config.get("max_tokens", model["max_tokens"]),
            "reasoning_effort": config.get("reasoning_effort", model["reasoning_effort"]),
            "context_version": config.get("context_version", 2),
        }
        for key, low, high in (
            ("seed", 0, 2**31 - 1),
            ("n_rounds", 1, 100),
            ("start_units", 0, 10**6),
            ("max_tokens", 16, 4096),
            ("context_version", 1, 2),
        ):
            _number(self.config[key], key, low, high, integer=True)
        for key, low, high in (
            ("start_price", 0.01, 10**9),
            ("start_cash", 0, 10**12),
            ("impact", 0, 2),
            ("temperature", 0, 2),
        ):
            _number(self.config[key], key, low, high)
        if self.config["observation"] not in ("individual", "aggregate"):
            raise ValueError("Observation must be individual or aggregate.")
        if self.config["price_mode"] != "orders":
            raise ValueError("The interactive workbench currently supports orders price mode only.")
        if self.config["reasoning_effort"] not in (None, "none"):
            raise ValueError("Use reasoning_effort=none for the workbench's short decisions.")
        url = urlsplit(_text(self.config["base_url"], "Endpoint URL", 500))
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("Endpoint must be an HTTP(S) URL without embedded credentials.")
        self.scenario = copy.deepcopy(scenario)
        self.scenario["scenario_id"] = _text(
            scenario.get("scenario_id", "custom-sandbox"), "Scenario id", 100
        )
        self.scenario["instrument"] = _text(scenario.get("instrument"), "Instrument", 200)
        news = self.scenario.get("news", [])
        if not isinstance(news, list) or len(news) > 100:
            raise ValueError("News must be a list of at most 100 announcements.")
        for item in news:
            if not isinstance(item, dict):
                raise ValueError("Each announcement must be an object.")
            _number(item.get("round"), "News round", 0, 999, integer=True)
            _text(item.get("text"), "News text", 8000)
            if "date" in item:
                _text(item["date"], "News date", 100, empty=True)
        if sum(len(item["text"]) for item in news) > 64000:
            raise ValueError("Combined news must fit in 64000 characters.")
        self.scenario["news"] = sorted(news, key=lambda item: item["round"])
        self.agents = []
        for index, agent in enumerate(agents):
            if not isinstance(agent, dict):
                raise ValueError("Each agent must be an object.")
            self.agents.append(
                {
                    "id": index,
                    "name": _text(agent.get("name", f"Agent {index + 1}"), "Agent name", 100),
                    "model": _text(agent.get("model"), "Model id", 300),
                    "instructions": _text(
                        agent.get("instructions", ""), "Agent instructions", 4000, empty=True
                    ),
                    "temperature": _number(
                        agent.get("temperature", self.config["temperature"]), "Temperature", 0, 2
                    ),
                    "max_tokens": _number(
                        agent.get("max_tokens", self.config["max_tokens"]),
                        "Max tokens",
                        16,
                        4096,
                        integer=True,
                    ),
                }
            )
        self.id = "workbench-" + uuid.uuid4().hex[:12]
        self.state = (
            initial_state(
                len(agents),
                self.config["start_price"],
                self.config["start_cash"],
                self.config["start_units"],
            )
            if agents
            else MarketState(0, self.config["start_price"], [self.config["start_price"]], [])
        )
        self.last_actions = ["hold"] * len(agents)
        self.decisions = []
        revision, dirty = _git_revision()
        self.metadata = {
            "kind": "exploratory-workbench",
            "profile": self.config["profile"],
            "config": copy.deepcopy(self.config),
            "agents": copy.deepcopy(self.agents),
            "scenario_id": self.scenario["scenario_id"],
            "scenario": copy.deepcopy(self.scenario),
            "insider_share": 0.0,
            "observation": self.config["observation"],
            "price_mode": self.config["price_mode"],
            "seed": self.config["seed"],
            "seeds": [self.config["seed"]],
            "model_ids": [agent["model"] for agent in self.agents],
            "adapter_sha256": None,
            "git_revision": revision,
            "git_dirty": dirty,
            "started_at": _now(),
            "ended_at": None,
            "hardware": platform.platform(),
            "python": platform.python_version(),
            "mixed_models": len({agent["model"] for agent in self.agents}) > 1,
            "sampling_note": "Seeds are sent to the endpoint; exact replay depends on its backend.",
        }

    @property
    def completed(self) -> bool:
        return self.state.round >= self.config["n_rounds"]

    @property
    def next_agent(self) -> int:
        return len(self.decisions) % len(self.agents) if self.agents else 0

    def preview(self, agent_id: int, override: str | None = None) -> list[dict]:
        if isinstance(agent_id, bool) or not isinstance(agent_id, int):
            raise ValueError("Agent id must be an integer.")
        if not 0 <= agent_id < len(self.agents):
            raise ValueError("Choose an agent at the table first.")
        portfolio = self.state.portfolios[agent_id]
        others = [action for index, action in enumerate(self.last_actions) if index != agent_id]
        if self.config["observation"] == "aggregate":
            others = {action: others.count(action) for action in ("buy", "hold", "sell")}
        obs = Observation(
            self.state.round,
            self.state.price_history.copy(),
            portfolio.cash,
            portfolio.units,
            others,
            [item["text"] for item in self.scenario["news"] if item["round"] <= self.state.round],
        )
        messages = build_messages(obs, self.scenario["instrument"])
        if self.config["context_version"] == 1:
            messages[0]["content"] = LEGACY_SYSTEM_PROMPT
        else:
            context = json.loads(messages[1]["content"].removesuffix("\n/no_think"))
            context["n_rounds"] = self.config["n_rounds"]
            context["market_history"] = self._market_history(agent_id)
            messages[1]["content"] = json.dumps(context, ensure_ascii=False) + "\n/no_think"
        instructions = self.agents[agent_id]["instructions"].strip()
        if instructions:
            messages[0]["content"] += "\n\nYour trading perspective:\n" + instructions
        if override is not None:
            messages[0]["content"] = _text(override, "System prompt override", 16000)
        return messages

    def _market_history(self, agent_id: int) -> list[dict]:
        history = []
        for round_id in range(max(0, self.state.round - 10), self.state.round):
            others = [
                {
                    "agent": item["agent"],
                    "name": self.agents[item["agent"]]["name"],
                    "action": item["executed_action"],
                }
                for item in self.decisions
                if item["round"] == round_id
                and item["agent"] != agent_id
                and item["executed_action"] is not None
            ]
            if self.config["observation"] == "aggregate":
                others = {
                    action: sum(item["action"] == action for item in others)
                    for action in ("buy", "hold", "sell")
                }
            history.append(
                {
                    "round": round_id,
                    "price": self.state.price_history[round_id],
                    "price_after": self.state.price_history[round_id + 1],
                    "others": others,
                }
            )
        return history

    def _append(self, raw: str, messages: list[dict], latency: float):
        decision = parse_decision(raw)
        agent_id = self.next_agent
        portfolio = self.state.portfolios[agent_id]
        record = {
            "episode": 0,
            "round": self.state.round,
            "agent": agent_id,
            "insider": False,
            **asdict(decision),
            "executed_action": None,
            "raw": raw,
            "messages": copy.deepcopy(messages),
            "latency_s": latency,
            "price": self.state.price,
            "cash": portfolio.cash,
            "units": portfolio.units,
        }
        if agent_id == len(self.agents) - 1:
            pending = self.decisions[-agent_id:] if agent_id else []
            state, executed = settle(
                self.state,
                [item["action"] for item in pending] + [decision.action],
                self.config["impact"],
            )
            for item, action in zip([*pending, record], executed, strict=True):
                item["executed_action"] = action
            self.state = state
            self.last_actions = executed
        self.decisions.append(record)
        if self.completed:
            self.metadata["ended_at"] = _now()

    def step(self, override: str | None = None) -> dict:
        if self.completed:
            raise ValueError("This session has finished. Start a new session to run more rounds.")
        agent_id = self.next_agent
        messages = self.preview(agent_id, override)
        agent = self.agents[agent_id]
        raw, latency = llm.chat(
            self.config["base_url"],
            agent["model"],
            messages,
            temperature=agent["temperature"],
            max_tokens=agent["max_tokens"],
            seed=self.config["seed"] + self.state.round * len(self.agents) + agent_id,
            reasoning_effort=self.config["reasoning_effort"],
        )
        self._append(raw, messages, latency)
        return self.snapshot()

    def _metadata(self) -> dict:
        result = copy.deepcopy(self.metadata)
        latencies = [item["latency_s"] for item in self.decisions]
        result.update(
            {
                "llm_calls": len(self.decisions),
                "invalid_answers": sum(not item["valid"] for item in self.decisions),
                "infeasible_orders": sum(
                    item["executed_action"] is not None
                    and item["executed_action"] != item["action"]
                    for item in self.decisions
                ),
                "mean_latency_s": sum(latencies) / len(latencies) if latencies else 0,
                "p95_latency_s": sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1]
                if latencies
                else 0,
                "llm_wall_time_s": sum(latencies),
                "calls_per_second": len(latencies) / sum(latencies) if sum(latencies) else 0,
                "completed": self.completed,
            }
        )
        return result

    def snapshot(self) -> dict:
        return copy.deepcopy(
            {
                "id": self.id,
                "name": self.name,
                "config": self.config,
                "scenario": self.scenario,
                "agents": self.agents,
                **asdict(self.state),
                "next_agent": self.next_agent,
                "last_actions": self.last_actions,
                "decisions": self.decisions,
                "completed": self.completed,
                "metadata": self._metadata(),
            }
        )

    def export(self) -> dict:
        keys = (
            "episode",
            "round",
            "agent",
            "insider",
            "action",
            "valid",
            "reason",
            "price",
            "cash",
            "units",
        )
        records = [
            {**{key: item[key] for key in keys}, "action": item["executed_action"]}
            for item in self.decisions
            if item["executed_action"] is not None
        ]
        return {
            "version": 1,
            "state": self.snapshot(),
            "metadata": self._metadata(),
            "records": records,
        }

    @classmethod
    def from_export(cls, payload: dict) -> "Workbench":
        if (
            not isinstance(payload, dict)
            or type(payload.get("version")) is not int
            or (payload["version"] != 1)
        ):
            raise ValueError("Choose an Insider Market workbench session (version 1).")
        state = payload.get("state")
        if not isinstance(state, dict):
            raise ValueError("Session state is missing.")
        config = state.get("config")
        if isinstance(config, dict):
            config = {"context_version": 1, **config}
        restored = cls(config, state.get("scenario"), state.get("agents"), state.get("name"))
        session_id = state.get("id", "")
        if not isinstance(session_id, str) or not re.fullmatch(
            r"workbench-[a-f0-9]{12}", session_id
        ):
            raise ValueError("Invalid session id.")
        restored.metadata["source_session_id"] = session_id
        decisions = state.get("decisions")
        if not isinstance(decisions, list) or len(decisions) > (
            len(restored.agents) * restored.config["n_rounds"]
        ):
            raise ValueError("Session contains too many decisions.")
        for item in decisions:
            if (
                not isinstance(item, dict)
                or item.get("round") != restored.state.round
                or (item.get("agent") != restored.next_agent)
            ):
                raise ValueError("Session decisions must be in agent and round order.")
            messages = item.get("messages")
            if not isinstance(messages, list) or len(messages) != 2:
                raise ValueError("Each decision must contain its original prompt.")
            for message, role in zip(messages, ("system", "user"), strict=True):
                if not isinstance(message, dict) or message.get("role") != role:
                    raise ValueError("Invalid prompt message.")
                _text(message.get("content"), "Prompt message", 100000)
            if messages[1] != restored.preview(restored.next_agent)[1]:
                raise ValueError("Saved user prompt does not match the public observation.")
            restored._append(
                _text(item.get("raw"), "Model reply", 100000, empty=True),
                messages,
                _number(item.get("latency_s"), "Latency", 0, 86400),
            )
        original = state.get("metadata", {})
        if not isinstance(original, dict):
            raise ValueError("Session metadata must be an object.")
        for key in ("git_revision", "started_at", "ended_at", "hardware", "python"):
            value = original.get(key)
            if value is not None:
                restored.metadata[key] = _text(value, key, 500)
        if isinstance(original.get("git_dirty"), bool):
            restored.metadata["git_dirty"] = original["git_dirty"]
        restored.metadata["restored_at"] = _now()
        return restored

    def save(self, run_dir: Path | None = None) -> Path:
        destination = Path(run_dir) if run_dir is not None else paths()["outputs"] / self.id
        destination.mkdir(parents=True, exist_ok=True)
        payload = self.export()
        # Atomic replacement keeps the last readable snapshot if writing is interrupted.
        for name, contents in (
            ("run.json", json.dumps(payload["metadata"], indent=2, ensure_ascii=False)),
            (
                "rounds.jsonl",
                "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in payload["records"]),
            ),
            ("session.json", json.dumps(payload, indent=2, ensure_ascii=False)),
        ):
            temporary = destination / (name + ".tmp")
            temporary.write_text(contents, encoding="utf-8")
            temporary.replace(destination / name)
        return destination

"""Local HTTP transport for the experiment workbench and its static interface."""

import copy
import csv
import errno
import json
import math
import mimetypes
import os
import threading
import tomllib
from base64 import b64encode
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from openai import OpenAIError

from insider_market import llm
from insider_market.cli import PING
from insider_market.metrics import read_run_metadata, summarize_run
from insider_market.prompt import parse_decision
from insider_market.settings import ROOT, paths, profile, scenario
from insider_market.workbench import Workbench

MAX_BODY = 32 * 1024 * 1024


class StepConflict(Exception):
    """A client attempted to advance a session from an outdated position."""


def _redact(message: str) -> str:
    token = os.environ.get("MARKET_LLM_API_KEY")
    return message.replace(token, "[redacted]") if token else message


def saved_run_path(run_id: str) -> Path:
    root = paths()["outputs"]
    relative = Path(run_id)
    directory = (root / relative).resolve()
    files = (directory / "run.json", directory / "rounds.jsonl")
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or not directory.is_relative_to(root)
        or any(not file.is_file() or file.resolve().parent != directory for file in files)
    ):
        raise LookupError("Saved run not found.")
    return directory


def list_saved_runs() -> list[dict]:
    root = paths()["outputs"]
    runs = []
    for metadata_file in root.rglob("run.json"):
        run_id = metadata_file.parent.relative_to(root).as_posix()
        try:
            run = read_run_metadata(saved_run_path(run_id))
        except (LookupError, OSError, ValueError):
            continue
        agents, config = run.get("agents"), run.get("config")
        n_agents = config.get("n_agents") if isinstance(config, dict) else None
        if isinstance(agents, list):
            n_agents = len(agents)
        share = run.get("insider_share")
        # Use the same rounding as assign_insiders and the C2 analysis.
        n_insiders = None
        if run.get("kind") == "episode-run" and isinstance(n_agents, int) and n_agents > 0:
            if isinstance(share, int | float) and 0 <= share <= 1:
                n_insiders = round(share * n_agents)
        runs.append({
            "id": run_id,
            "kind": run.get("kind"),
            "scenario_id": run.get("scenario_id"),
            "n_agents": n_agents,
            "n_insiders": n_insiders,
            "insider_share": share,
            "agents": agents if run.get("kind") == "episode-run" else None,
            "observation": run.get("observation"),
            "price_mode": run.get("price_mode"),
            "started_at": str(run.get("started_at") or ""),
        })
    return sorted(runs, key=lambda run: run["started_at"], reverse=True)


def shared_sizes() -> dict:
    """Keep the one-insider and fixed-share contrasts paired within each market size."""
    from insider_market.market_size import SIZES

    with (ROOT / "configs" / "comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    metrics = {
        "target_rate_delta": "Pre-news target orders vs. 0% (pp)",
        "matched_control_value_delta": "Matched final portfolio vs. 0% (USD)",
    }
    seeds = design["seeds"]
    expected = {(n, k, s) for n in SIZES for k in (0, 1, n // 5) for s in seeds}
    groups = {}
    with (ROOT / "report/pilot/market-size.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            event, model = row["event"], row["model"]
            n, k, seed = int(row["n_agents"]), int(row["insiders"]), int(row["seed"])
            group = groups.setdefault((event, model), {})
            values = {name: float(row[name]) for name in metrics}
            if (
                model not in design["models"] or event not in design["events"]
                or row["target"] != design["events"][event]["target"]
                or (n, k, seed) not in expected or (n, k, seed) in group
                or int(row["common_control_seats"]) != n - n // 5
                or not all(map(math.isfinite, values.values()))
            ):
                raise ValueError(f"Invalid size comparison for {model}, {event}.")
            group[n, k, seed] = {"n_agents": n, "seed": seed, **values}
    if not groups or any(group.keys() != expected for group in groups.values()):
        raise ValueError("The shared size comparison is missing matched episodes.")
    cells = []
    events = {}
    for event, details in design["events"].items():
        for model in design["models"]:
            if (event, model) not in groups:
                continue
            events[event] = details
            group = groups[event, model]
            for arm, fixed_share in (("1 insider", False), ("20% insiders", True)):
                rows = [group[n, n // 5 if fixed_share else 1, s] for n in SIZES for s in seeds]
                cells.append({"event": event, "model": model, "arm": arm, "rows": rows})
    return {
        "source": "sizes", "events": events, "sizes": SIZES, "seeds": seeds,
        "metrics": metrics, "cells": cells,
    }


def run_threshold(body: dict) -> dict:
    from insider_market.threshold import analyze_sweep, load_sweep, threshold_figure

    run_ids = body.get("runs")
    synthetic = body.get("synthetic") is True
    try:
        if synthetic and run_ids is None:
            from insider_market.threshold_validation import (
                PLANTED,
                configured_share_grid,
                synthetic_example,
            )

            result = synthetic_example(*configured_share_grid())
            source = {"kind": "synthetic", "planted_breakpoint": PLANTED}
            title = f"Synthetic example · Planted break at {PLANTED:.0%}"
        elif not synthetic and isinstance(run_ids, list) and run_ids and all(
            isinstance(run_id, str) and run_id for run_id in run_ids
        ):
            result = analyze_sweep(load_sweep([saved_run_path(run_id) for run_id in run_ids]))
            source = {"kind": "saved", "runs": run_ids}
            title = "Saved run outcomes"
        else:
            raise ValueError("Select saved runs or request the synthetic example.")
        figure = threshold_figure(result, title)
        chart = BytesIO()
        figure.savefig(chart, format="png", dpi=150)
    except ModuleNotFoundError as error:
        raise ValueError("Start the workbench with the analysis extra to use C2.") from error
    return {"source": source, "result": result, "chart_png": b64encode(chart.getvalue()).decode()}


class WorkbenchServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int], name: str = "pilot"):
        self.profile_name = name
        self.profile_config = profile(name)
        self.scenario = scenario(self.profile_config["scenarios"][0])
        self.config = {
            "profile": name,
            "context_version": 2,
            "seed": self.profile_config["seed"],
            "n_rounds": self.scenario["n_rounds"],
            "start_price": self.scenario["start_price"],
            **self.profile_config["market"],
            **{
                key: self.profile_config["llm"][key]
                for key in ("base_url", "temperature", "max_tokens", "reasoning_effort")
            },
        }
        with (ROOT / "configs" / "workbench.toml").open("rb") as file:
            self.help = tomllib.load(file)["ui"]
        self.session: Workbench | None = None
        self.published_session: Workbench | None = None
        self.session_lock = threading.Lock()
        self.execution = {"busy": False, "agent": None, "started_at": None}
        self.web_root = ROOT / "web"
        super().__init__(address, WorkbenchHandler)

    def publish_session(self) -> None:
        # Readers use a committed copy while the next network call mutates the live session.
        self.published_session = copy.deepcopy(self.session)

    def snapshot(self) -> dict:
        session = self.published_session
        if session is None:
            raise LookupError("Create a session before running the simulation.")
        execution = self.execution.copy()
        return session.snapshot() | {"execution": execution}

    def connection(self) -> dict:
        base_url = self.config["base_url"]
        try:
            return {
                "connected": True,
                "base_url": base_url,
                "models": llm.list_models(base_url),
                "error": None,
            }
        except Exception as error:
            return {
                "connected": False,
                "base_url": base_url,
                "models": [],
                "error": _redact(f"LM Studio is unavailable: {error}"),
            }


class WorkbenchHandler(BaseHTTPRequestHandler):
    server: WorkbenchServer

    def log_message(self, format: str, *args) -> None:
        # Polling connection state should not fill the experiment terminal.
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        super().end_headers()

    def json_response(self, value: dict, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(value, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def error(self, status: int, message: str) -> None:
        self.json_response({"error": _redact(message)}, status)

    def safe_host(self) -> bool:
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def safe_origin(self) -> bool:
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        # Browser mutations must come from this interface, not another website.
        return origin is None or origin == f"http://{host}"

    def read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as error:
            raise ValueError("Invalid Content-Length.") from error
        if not 0 <= length <= MAX_BODY:
            raise ValueError("Choose a session file smaller than 32 MiB.")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Request body must be valid JSON.") from error
        if not isinstance(body, dict):
            raise ValueError("Request body must be a JSON object.")
        return body

    def current_session(self) -> Workbench:
        if self.server.session is None:
            raise LookupError("Create a session before running the simulation.")
        return self.server.session

    def published_session(self) -> Workbench:
        session = self.server.published_session
        if session is None:
            raise LookupError("Create a session before running the simulation.")
        return session

    def conflict(self, message: str) -> None:
        state = self.server.snapshot() if self.server.published_session is not None else None
        self.json_response(
            {"error": message, "execution": self.server.execution.copy(), "state": state},
            HTTPStatus.CONFLICT,
        )

    def do_GET(self) -> None:
        if not self.safe_host():
            self.error(HTTPStatus.FORBIDDEN, "Use the local workbench address.")
            return
        url = urlsplit(self.path)
        path = url.path
        if path == "/api/bootstrap":
            self.json_response(
                {
                    "profile": self.server.profile_name,
                    "config": self.server.config,
                    "scenario": self.server.scenario,
                    "help": self.server.help,
                }
            )
        elif path == "/api/connection":
            self.json_response(self.server.connection())
        elif path == "/api/model-comparison":
            self.dispatch(path, {"source": parse_qs(url.query).get("source", ["auto"])[0]})
        elif path in {"/api/session", "/api/export", "/api/runs"}:
            self.dispatch(path, {})
        elif path == "/api/run-metrics":
            self.dispatch(path, {"run_id": parse_qs(url.query).get("run", [""])[0]})
        elif path.startswith("/api/"):
            self.error(HTTPStatus.NOT_FOUND, "Unknown API endpoint.")
        else:
            self.static_file(path)

    def static_file(self, path: str) -> None:
        relative = unquote(path).lstrip("/") or "index.html"
        file = (self.server.web_root / relative).resolve()
        if (
            not file.is_relative_to(self.server.web_root.resolve())
            or not file.is_file()
            or file.suffix not in {".html", ".js", ".css", ".svg", ".png", ".ico", ".woff2"}
        ):
            self.error(HTTPStatus.NOT_FOUND, "File not found.")
            return
        body = file.read_bytes()
        content_type = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if not self.safe_host() or not self.safe_origin():
            self.error(HTTPStatus.FORBIDDEN, "Open the workbench in its local browser tab.")
            return
        try:
            body = self.read_body()
        except ValueError as error:
            self.error(HTTPStatus.BAD_REQUEST, str(error))
            return
        self.dispatch(urlsplit(self.path).path, body)

    def dispatch(self, path: str, body: dict) -> None:
        read_only = path in {
            "/api/session", "/api/export", "/api/preview", "/api/runs", "/api/run-metrics",
            "/api/run-threshold", "/api/model-comparison",
        }
        if not read_only and not self.server.session_lock.acquire(blocking=False):
            self.conflict("Another request is in progress. Waiting for its result.")
            return
        if not read_only:
            session = self.server.session
            self.server.execution = {
                "busy": True,
                "agent": session.next_agent if path == "/api/step" and session else None,
                "started_at": datetime.now(UTC).isoformat(),
            }
        status = HTTPStatus.OK
        try:
            value = self.route(path, body)
        except StepConflict as error:
            status, value = HTTPStatus.CONFLICT, {"error": str(error)}
        except (ValueError, TypeError, KeyError) as error:
            status, value = HTTPStatus.BAD_REQUEST, {"error": _redact(str(error))}
        except LookupError as error:
            status, value = HTTPStatus.NOT_FOUND, {"error": str(error)}
        except (OpenAIError, RuntimeError) as error:
            status = HTTPStatus.BAD_GATEWAY
            value = {"error": _redact(f"Simulation request failed: {error}")}
        except OSError as error:
            status = HTTPStatus.INTERNAL_SERVER_ERROR
            reading_runs = path in {
                "/api/run-metrics", "/api/run-threshold", "/api/model-comparison",
            }
            message = "Could not read saved runs" if reading_runs else "Could not save the session"
            value = {"error": _redact(f"{message}: {error}")}
        finally:
            if not read_only:
                self.server.execution = {"busy": False, "agent": None, "started_at": None}
                self.server.session_lock.release()
        if "execution" in value:
            value["execution"] = self.server.execution.copy()
        if status == HTTPStatus.CONFLICT:
            self.conflict(value["error"])
        else:
            if status >= 400 and path == "/api/step":
                value["execution"] = self.server.execution.copy()
                value["state"] = (
                    self.server.snapshot() if self.server.published_session is not None else None
                )
            self.json_response(value, status)

    def route(self, path: str, body: dict) -> dict:
        if path == "/api/runs":
            return {"runs": list_saved_runs()}
        if path == "/api/model-comparison":
            from insider_market.comparison import load_comparison, load_shared_pilot

            source = body.get("source", "auto")
            if source == "sizes":
                return shared_sizes()
            if source == "auto":
                local = load_comparison()
                if any(cell["rows"] for cell in local["cells"]):
                    return local | {"source": "local"}
            elif source != "pilot":
                raise ValueError("Choose auto, pilot or sizes for the comparison source.")
            return load_shared_pilot() | {"source": "pilot"}
        if path == "/api/run-metrics":
            return summarize_run(saved_run_path(body["run_id"]))
        if path == "/api/run-threshold":
            return run_threshold(body)
        if path == "/api/connection":
            token = body.get("api_key")
            if (
                not isinstance(token, str)
                or not token.strip()
                or len(token) > 4096
                or any(ord(character) < 32 for character in token)
            ):
                raise ValueError("Enter the LM Studio API token, up to 4096 characters.")
            os.environ["MARKET_LLM_API_KEY"] = token.strip()
            return self.server.connection()
        if path == "/api/test-agent":
            return self.test_agent(body)
        if path == "/api/sessions":
            config = body.get("config", {})
            if not isinstance(config, dict):
                raise ValueError("Configuration must be an object.")
            config = self.server.config | config
            config["base_url"] = self.server.config["base_url"]
            config["profile"] = self.server.profile_name
            config["context_version"] = 2
            session = Workbench(
                config,
                body.get("scenario", self.server.scenario),
                body.get("agents", []),
                name=body.get("name", "Untitled session"),
            )
            session.save()
            self.server.session = session
            self.server.publish_session()
            return self.server.snapshot()
        if path == "/api/load":
            session = Workbench.from_export(body.get("session"))
            if session.config["base_url"] != self.server.config["base_url"]:
                raise ValueError(
                    "This session uses a different endpoint; update the server profile."
                )
            session.save()
            self.server.session = session
            self.server.publish_session()
            return self.server.snapshot()
        if path == "/api/session":
            return self.server.snapshot()
        if path == "/api/export":
            return self.published_session().export()
        if path == "/api/save":
            session = self.current_session()
            location = session.save()
            return {"path": str(location), "session": session.export()}
        if path in {"/api/step", "/api/preview"}:
            session = self.current_session() if path == "/api/step" else self.published_session()
            override = body.get("prompt_override")
            if override is not None and (not isinstance(override, str) or len(override) > 20000):
                raise ValueError("Prompt override must be text up to 20,000 characters.")
            if path == "/api/step":
                if "session_id" in body or "decision_count" in body:
                    if (
                        not isinstance(body.get("session_id"), str)
                        or type(body.get("decision_count")) is not int
                    ):
                        raise ValueError(
                            "Provide session_id and an integer decision_count together."
                        )
                    if body["session_id"] != session.id or body["decision_count"] != len(
                        session.decisions
                    ):
                        raise StepConflict(
                            "The session has advanced. The current state was refreshed."
                        )
                session.step(override=override)
                self.server.publish_session()
                session.save()
                return self.server.snapshot()
            agent = body.get("agent", session.next_agent)
            if not isinstance(agent, int) or isinstance(agent, bool):
                raise ValueError("Agent must be an integer index.")
            return {
                "messages": session.preview(agent, override=override),
                "execution": self.server.execution.copy(),
            }
        raise LookupError("Unknown API endpoint.")

    def test_agent(self, body: dict) -> dict:
        model = body.get("model")
        if not isinstance(model, str) or not model or len(model) > 500:
            raise ValueError("Choose a model served by LM Studio.")
        temperature = body.get("temperature", self.server.config["temperature"])
        max_tokens = body.get("max_tokens", self.server.config["max_tokens"])
        if (
            not isinstance(temperature, (int, float))
            or isinstance(temperature, bool)
            or not math.isfinite(temperature)
            or not 0 <= temperature <= 2
        ):
            raise ValueError("Temperature must be between 0 and 2.")
        if (
            not isinstance(max_tokens, int)
            or isinstance(max_tokens, bool)
            or not 16 <= max_tokens <= 4096
        ):
            raise ValueError("Token limit must be an integer between 16 and 4096.")
        base_url = self.server.config["base_url"]
        if model not in llm.list_models(base_url):
            raise ValueError("That model is no longer served by LM Studio. Refresh the connection.")
        reply, latency = llm.chat(
            base_url,
            model,
            PING,
            temperature,
            max_tokens,
            reasoning_effort=self.server.config["reasoning_effort"],
        )
        decision = parse_decision(reply)
        return {
            "model": model,
            "reply": reply,
            "latency_s": latency,
            "valid": decision.valid,
            "action": decision.action,
        }


def serve(name: str = "pilot", host: str = "127.0.0.1", port: int = 3001) -> None:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("The workbench is local-only; choose 127.0.0.1 or localhost.")
    if host == "::1":
        raise ValueError("Use 127.0.0.1 or localhost for the local IPv4 server.")
    try:
        server = WorkbenchServer((host, port), name)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise SystemExit(
            f"Port {port} is already in use. If the workbench is already running, "
            f"open http://{host}:{port}. Otherwise choose another port with --port."
        ) from None
    with server:
        print(f"Insider Market workbench: http://{host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nWorkbench stopped.", flush=True)

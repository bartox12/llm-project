import errno
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from shutil import copytree
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from insider_market import api as api_module
from insider_market import llm, threshold_validation
from insider_market.api import WorkbenchServer, serve
from insider_market.cli import run_episodes


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    monkeypatch.delenv("MARKET_LLM_API_KEY", raising=False)
    monkeypatch.setattr(llm, "list_models", lambda url: ["test-model"])
    monkeypatch.setattr(llm, "chat", lambda *args, **kwargs: ('{"action":"buy"}', 0.05))
    server = WorkbenchServer(("127.0.0.1", 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(path, body=None, *, method=None, headers=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
        req = Request(
            f"http://127.0.0.1:{server.server_port}{path}",
            data=data,
            headers={"Content-Type": "application/json", **(headers or {})},
            method=method,
        )
        try:
            response = urlopen(req, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            payload = response.read()
            if response.headers.get_content_type() == "application/json":
                payload = json.loads(payload)
            return response.status, payload

    yield request, server, tmp_path
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)


def create_session(request, rounds=2):
    status, payload = request(
        "/api/sessions",
        {
            "name": "HTTP pilot",
            "config": {"n_rounds": rounds},
            "agents": [{"name": "Ada", "model": "test-model"}],
        },
    )
    assert status == 200
    return payload


def test_bootstrap_is_fast_and_static_files_are_confined(api, monkeypatch):
    request, _, _ = api

    def no_connection(url):
        pytest.fail("Bootstrap must not call LM Studio")

    monkeypatch.setattr(llm, "list_models", no_connection)
    status, bootstrap = request("/api/bootstrap")
    assert status == 200
    assert bootstrap["profile"] == "pilot"
    assert bootstrap["config"]["seed"] == 42
    assert "program_url" in bootstrap["help"]
    assert request("/")[0] == 200
    assert request("/%2e%2e/AGENTS.md")[0] == 404
    assert request("/api/step")[0] == 404


def test_saved_runs_metrics_cover_nested_and_incomplete_sessions(api, monkeypatch):
    request, server, outputs = api
    initial = create_session(request, rounds=1)
    run_id = initial["id"]
    status, summary = request(f"/api/run-metrics?run={run_id}")
    assert status == 200 and summary["episodes"] == []

    status, final = request("/api/step", {})
    assert status == 200 and final["completed"]
    copytree(outputs / run_id, outputs / "group" / run_id)
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: pytest.fail("Metrics called a model"))

    with server.session_lock:
        status, listing = request("/api/runs")
        assert status == 200
        assert {item["id"] for item in listing["runs"]} == {run_id, f"group/{run_id}"}
        assert all(run["n_agents"] == 1 and run["n_insiders"] is None for run in listing["runs"])
        status, summary = request(f"/api/run-metrics?run=group%2F{run_id}")
        assert status == 200
    episode = summary["episodes"][0]
    assert episode["prices"][-1] == final["price"]
    assert episode["agents"][0]["name"] == "Ada"
    assert episode["copy_rate"] is None and episode["price_adjustment_rounds"] is None
    assert episode["news_round_return"] is None
    assert request("/api/run-metrics?run=%2E%2E")[0] == 404


def test_runs_list_shows_realized_market_size(api):
    request, _, outputs = api
    for seats in (10, 15, 20):
        run = outputs / f"n{seats}"
        run.mkdir()
        (run / "run.json").write_text(json.dumps({
            "kind": "episode-run", "config": {"n_agents": seats}, "insider_share": 0.1,
        }))
        (run / "rounds.jsonl").touch()
    _, listing = request("/api/runs")
    assert {run["n_agents"]: run["n_insiders"] for run in listing["runs"]} == {
        10: 1, 15: 2, 20: 2,
    }


def test_comparison_source_keeps_partial_local_runs_separate(api, monkeypatch):
    from insider_market import comparison

    request, server, _ = api
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: pytest.fail("Comparison called a model"))
    with server.session_lock:
        status, initial = request("/api/model-comparison")
        assert status == 200 and initial["source"] == "pilot"
        assert sum(len(cell["rows"]) for cell in initial["cells"]) == 108
        partial = {"cells": [{"rows": [{"share": 0.05}]}, {"rows": []}]}
        monkeypatch.setattr(comparison, "load_comparison", lambda: partial)
        assert request("/api/model-comparison")[1] == partial | {"source": "local"}
        assert request("/api/model-comparison?source=pilot")[1] == initial
        assert request("/api/model-comparison?source=other")[0] == 400


def test_threshold_example_and_saved_sweeps_stay_read_only(api, monkeypatch):
    pytest.importorskip("pandas")
    pytest.importorskip("matplotlib")
    request, server, _ = api
    runs = [
        run_episodes("pilot", "oil-2026-example", share, 3, "rule").name
        for share in (0, 0.1, 0.25, 0.5, 0.75)
    ]
    monkeypatch.setattr(threshold_validation, "profile", lambda name: {
        "n_agents": 20, "insider_shares": [0, 0.1, 0.25, 0.5, 0.75],
    })
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: pytest.fail("Threshold called a model"))
    with server.session_lock:
        status, demo = request("/api/run-threshold", {"synthetic": True})
        assert status == 200 and demo["source"]["kind"] == "synthetic"
        assert demo["source"]["planted_breakpoint"] == 0.35
        assert demo["result"]["breakpoint"] == pytest.approx(0.334)
        assert demo["chart_png"].startswith("iVBORw0KGgo")
        status, saved = request("/api/run-threshold", {"runs": runs})
        assert status == 200 and saved["source"] == {"kind": "saved", "runs": runs}
        assert saved["result"]["blocks_by_scenario"] == {"oil-2026-example": 3}
        assert saved["result"]["breakpoint"] is None
        assert saved["result"]["candidate_breakpoint"] is not None
        assert saved["chart_png"].startswith("iVBORw0KGgo")
    assert request("/api/run-threshold", {"runs": runs[:1]})[0] == 400
    assert request("/api/run-threshold", {"runs": ["../outside"]})[0] == 404


def test_http_round_persists_and_import_forks_without_overwriting(api):
    request, _, outputs = api
    initial = create_session(request)
    run_dir = outputs / initial["id"]
    assert (run_dir / "run.json").exists()
    status, preview = request("/api/preview", {"agent": 0})
    assert status == 200
    assert preview["messages"][0]["role"] == "system"
    status, stepped = request("/api/step", {})
    assert status == 200
    assert stepped["round"] == 1
    assert stepped["portfolios"][0]["units"] == initial["portfolios"][0]["units"] + 1
    records = (run_dir / "rounds.jsonl").read_text().splitlines()
    assert len(records) == 1
    assert json.loads(records[0])["cash"] == initial["portfolios"][0]["cash"]
    status, exported = request("/api/export")
    assert status == 200
    request("/api/step", {})
    complete = (run_dir / "session.json").read_text()
    status, loaded = request("/api/load", {"session": exported})
    assert status == 200
    assert loaded["id"] != initial["id"]
    assert loaded["metadata"]["source_session_id"] == initial["id"]
    assert loaded["round"] == 1
    assert (run_dir / "session.json").read_text() == complete
    assert (outputs / loaded["id"] / "session.json").exists()


def test_rejected_requests_do_not_replace_session(api):
    request, _, _ = api
    initial = create_session(request)
    assert request("/api/sessions", {"config": {"n_rounds": -1}})[0] == 400
    assert request("/api/load", {"session": {"version": 999}})[0] == 400
    assert request("/api/session")[1]["id"] == initial["id"]
    assert request("/api/step", [], method="POST")[0] == 400
    assert request("/api/step", raw=b"{oops", method="POST")[0] == 400
    assert request("/api/preview", {"agent": True})[0] == 400
    assert request("/api/step", {"prompt_override": []})[0] == 400
    assert request("/api/step", {}, headers={"Origin": "https://another-site.test"})[0] == 403
    assert request("/api/bootstrap", headers={"Host": "another-site.test"})[0] == 403


def test_simultaneous_steps_return_conflict(api):
    request, server, _ = api
    create_session(request)
    with server.session_lock:
        assert request("/api/step", {})[0] == 409
    assert request("/api/session")[1]["round"] == 0


def test_inspection_stays_available_during_step_and_stale_retries_do_not_advance(api, monkeypatch):
    request, _, _ = api
    initial = create_session(request)
    entered, release = threading.Event(), threading.Event()
    calls = []

    def chat(*args, **kwargs):
        calls.append(args)
        entered.set()
        assert release.wait(timeout=4)
        return '{"action":"buy"}', 0.05

    monkeypatch.setattr(llm, "chat", chat)
    expected = {"session_id": initial["id"], "decision_count": 0}
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(request, "/api/step", expected)
        try:
            assert entered.wait(timeout=2)
            status, state = request("/api/session")
            assert status == 200
            assert state["execution"]["busy"] is True
            assert state["execution"]["agent"] == 0
            assert state["execution"]["started_at"]
            assert state["round"] == 0 and state["decisions"] == []
            status, preview = request("/api/preview", {"agent": 0})
            assert status == 200 and preview["execution"]["busy"] is True
            assert preview["messages"][1]["role"] == "user"
            status, exported = request("/api/export")
            assert status == 200 and exported["state"]["decisions"] == []
            status, conflict = request("/api/step", expected)
            assert status == 409 and conflict["execution"]["busy"] is True
            assert conflict["state"]["id"] == initial["id"]
        finally:
            release.set()
        status, state = pending.result(timeout=3)
    assert status == 200
    assert state["execution"]["busy"] is False
    assert len(state["decisions"]) == len(calls) == 1
    status, conflict = request("/api/step", expected)
    assert status == 409 and conflict["execution"]["busy"] is False
    assert len(conflict["state"]["decisions"]) == len(calls) == 1
    assert request("/api/step", {"session_id": initial["id"], "decision_count": 1})[0] == 200
    assert len(calls) == 2


def test_failed_step_clears_busy_and_returns_recoverable_state(api, monkeypatch):
    request, _, _ = api
    initial = create_session(request)

    def fail(*args, **kwargs):
        raise RuntimeError("Model unavailable")

    monkeypatch.setattr(llm, "chat", fail)
    status, failed = request("/api/step", {"session_id": initial["id"], "decision_count": 0})
    assert status == 502
    assert failed["execution"]["busy"] is False
    assert failed["state"]["decisions"] == []
    assert request("/api/session")[1]["execution"]["busy"] is False


def test_save_failure_keeps_completed_call_available_for_recovery(api, monkeypatch):
    request, server, _ = api
    initial = create_session(request)

    def fail():
        raise OSError("Disk unavailable")

    monkeypatch.setattr(server.session, "save", fail)
    status, failed = request("/api/step", {"session_id": initial["id"], "decision_count": 0})
    assert status == 500 and failed["execution"]["busy"] is False
    assert len(failed["state"]["decisions"]) == 1
    assert len(request("/api/session")[1]["decisions"]) == 1


def test_step_preconditions_reject_wrong_session_and_invalid_counts(api):
    request, _, _ = api
    initial = create_session(request)
    assert request("/api/step", {"session_id": "stale-session", "decision_count": 0})[0] == 409
    assert request("/api/step", {"session_id": initial["id"], "decision_count": True})[0] == 400
    assert request("/api/step", {"session_id": initial["id"]})[0] == 400
    assert request("/api/session")[1]["decisions"] == []


def test_model_test_reports_actual_response_and_validates_parameters(api):
    request, _, _ = api
    status, result = request("/api/test-agent", {"model": "test-model"})
    assert status == 200
    assert result["valid"] is True
    assert result["action"] == "buy"
    assert result["latency_s"] == 0.05
    assert request("/api/test-agent", {"model": "missing-model"})[0] == 400
    assert request("/api/test-agent", {"model": "test-model", "temperature": False})[0] == 400
    assert request("/api/test-agent", {"model": "test-model", "max_tokens": 1})[0] == 400


def test_token_stays_in_process_and_errors_redact_it(api, monkeypatch):
    request, _, outputs = api
    token = "synthetic-test-token"

    def authenticated(url):
        assert os.environ["MARKET_LLM_API_KEY"] == token
        return ["test-model"]

    monkeypatch.setattr(llm, "list_models", authenticated)
    status, connection = request("/api/connection", {"api_key": token})
    assert status == 200
    assert connection["connected"] is True
    assert token not in json.dumps(connection)
    create_session(request)
    assert token not in json.dumps(request("/api/export")[1])
    for file in outputs.rglob("*.json"):
        assert token not in file.read_text()

    def authentication_error(url):
        raise RuntimeError(f"Provider rejected {token}")

    monkeypatch.setattr(llm, "list_models", authentication_error)
    status, connection = request("/api/connection")
    assert status == 200
    assert connection["connected"] is False
    assert token not in connection["error"]
    assert "[redacted]" in connection["error"]
    assert request("/api/connection", {"api_key": "bad\ntoken"})[0] == 400


def test_starting_on_occupied_port_reports_url_and_keeps_server_running(api):
    request, server, _ = api
    with pytest.raises(SystemExit) as stopped:
        serve(port=server.server_port)
    message = str(stopped.value)
    assert f"Port {server.server_port} is already in use" in message
    assert f"http://127.0.0.1:{server.server_port}" in message
    assert "--port" in message
    assert request("/api/bootstrap")[0] == 200


def test_startup_does_not_hide_other_os_errors(monkeypatch):
    error = OSError(errno.EACCES, "Permission denied")

    def fail(*args):
        raise error

    monkeypatch.setattr(api_module, "WorkbenchServer", fail)
    with pytest.raises(OSError) as failed:
        serve()
    assert failed.value is error

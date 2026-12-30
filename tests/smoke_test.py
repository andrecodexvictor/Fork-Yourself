#!/usr/bin/env python3
"""Smoke test: offline, deterministic, no accounts, no network required.

    python3 tests/smoke_test.py
"""
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import Handler, full_run  # noqa: E402
from fork_yourself.base_self import seeded_demo  # noqa: E402
from fork_yourself.dossiers import run_decision  # noqa: E402
from fork_yourself.orchestrator import ForkOrchestrator  # noqa: E402
from fork_yourself.sweater import merged_sweater_svg, sweater_svg  # noqa: E402


def check(name: str, condition: bool) -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {name}")
    if not condition:
        raise SystemExit(f"smoke test failed: {name}")


def main() -> None:
    base = seeded_demo()
    check("seeded decision", base.decision == "Should I quit my job to start a company?")
    check("fictional persona only", "fictional" in base.persona_name)
    check("runway computed", base.runway_months == 6.0)

    result = run_decision(base)
    check("three dossiers", len(result["dossiers"]) == 3)
    check("timeline names", [d["name"] for d in result["dossiers"]] ==
          ["Stay", "Leap", "Leap in 6 months"])
    check("diaries present", all(len(d["diary"]) == 4 for d in result["dossiers"]))
    check("letters present", all(d["letter"] for d in result["dossiers"]))
    check("kill criteria present", all(d["kill_criteria"] for d in result["dossiers"]))
    check("anti-sycophancy check passes", result["disagreement_check"]["ok"])
    check("decision map metrics", set(result["decision_map"]) ==
          {"upside", "downside", "reversibility", "regret", "value_of_waiting"})
    check("merge closing line",
          result["merge"]["closing_line"] == "I lived three lives. I'm wearing the decision.")

    for kind in ("stay", "leap", "later"):
        svg = sweater_svg(kind, kind)
        check(f"sweater svg {kind}", svg.startswith("<svg") and "</svg>" in svg)
    check("merged sweater svg", "Merged" in merged_sweater_svg())

    orchestrator = ForkOrchestrator()
    check("forks simulated without explicit enablement", not orchestrator.configured)

    full = full_run(base)
    check("simulation labelled", "SIMULATED" in full["fork_orchestration"]["mode"])
    check("base_self.json written", Path(full["base_self_path"]).exists())
    check("box fallback labelled local-only",
          full["box"]["mode"] in ("local-only-fallback", "box-connector-gateway"))
    if full["box"]["mode"] == "local-only-fallback":
        check("local receipts say LOCAL-ONLY",
              all("LOCAL-ONLY" in r["label"] for r in full["box"]["receipts"]))

    root = Path(__file__).resolve().parents[1]
    landing = root.joinpath("index.html").read_text()
    for needle in ("Fork yourself", "Sweater Mode", "December 31st",
                   "wearing the decision", "Should I quit my job",
                   "Novelo", "assets/favicon.svg", "assets/mascot.webp",
                   "prefers-reduced-motion", "Merge this timeline",
                   "What's real here", "LOCAL-ONLY"):
        check(f"landing contains {needle!r}", needle in landing)
    check("landing == index", root.joinpath("landing.html").read_text() == landing)
    for asset in ("assets/mascot.webp", "assets/favicon.svg", "assets/logo.svg"):
        check(f"asset exists {asset}", root.joinpath(asset).exists())
    favicon = root.joinpath("assets/favicon.svg").read_text()
    check("favicon is yarn-ball mark", "Novelo" in favicon and "#14666b" in favicon)
    check("proof + share in full run",
          "proof" in full and "share_summary" in full
          and "fork-yourself-stay" in json.dumps(full["proof"]))

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
            check("GET /health", json.loads(r.read())["ok"] is True)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            check("GET / landing", b"Fork yourself" in r.read())
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/run",
            data=json.dumps({"decision": "Should I quit my job to start a company?"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=5) as r:
            payload = json.loads(r.read())
        check("POST /api/run dossiers", len(payload["dossiers"]) == 3)
        check("POST /api/run receipts labelled",
              all(r["label"] for r in payload["box"]["receipts"]))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/demo", timeout=5) as r:
            check("GET /api/demo", len(json.loads(r.read())["dossiers"]) == 3)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/proof", timeout=5) as r:
            check("GET /api/proof", "proof" in json.loads(r.read()))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/mascot.webp", timeout=5) as r:
            check("GET mascot webp", r.headers.get_content_type() == "image/webp"
                  and len(r.read()) > 10000)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/assets/favicon.svg", timeout=5) as r:
            check("GET favicon svg", b"Novelo" in r.read())
        bad = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/run",
            data=json.dumps({"decision": "", "chosen_key": "nope"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            urllib.request.urlopen(bad, timeout=5)
            check("POST /api/run validation rejects bad input", False)
        except urllib.error.HTTPError as exc:
            check("POST /api/run validation rejects bad input", exc.code == 400)
    finally:
        server.shutdown()

    print("\nAll smoke tests passed.")


if __name__ == "__main__":
    for name in list(os.environ):
        if name.startswith(("FY_", "FORK_YOURSELF_", "BOX_")):
            os.environ.pop(name)
    main()

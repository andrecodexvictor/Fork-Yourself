#!/usr/bin/env python3
"""Fork Yourself. One HTTP service per timeline, plus a standalone simulator."""
from __future__ import annotations

import argparse
import html
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from fork_yourself.base_self import BaseSelf, seeded_demo
from fork_yourself.dossiers import TIMELINES, run_decision
from fork_yourself.orchestrator import ForkOrchestrator
from fork_yourself.novi import plan, turn

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MAX_BODY_BYTES = 64 * 1024
VALID_CHOSEN = {t["key"] for t in TIMELINES}

SAVE_LOCK = threading.Lock()


def full_run(base: BaseSelf, chosen_key: str = "later", *, distributed=False, enrich=True) -> dict:
    if chosen_key not in VALID_CHOSEN:
        raise ValueError("Invalid choice")
    base.validate()
    coordinator = ForkOrchestrator(DATA)
    with SAVE_LOCK:
        base.save(DATA / "base_self.json")
    dossiers, box, execution = coordinator.collect(base, distributed=distributed, enrich=enrich)
    result = run_decision(base, chosen_key, dossiers=dossiers)
    uploaded = sum(r["mode"] == "box-connector-gateway" for r in box["receipts"])
    result.update(novi=plan(base), box=box, fork_orchestration=execution, proof=coordinator.proof(),
                  base_self_path="data/base_self.json")
    storage = f"{uploaded}/3 confirmed Box receipts" if uploaded else "LOCAL-ONLY dossiers"
    result["share_summary"] = (
        f'Fork Yourself with Novi · "{base.decision}" Three possible lives, 90 days each. '
        f'{execution["mode"]}. {storage}. '
        "Novi compared the risks, the regrets and the cost of waiting."
    )
    return result


def timeline_page(info):
    d = info["dossier"]
    esc = html.escape
    diary = "".join(f'<p><b>{esc(row["when"])}</b> · {esc(row["entry"])}</p>' for row in d["diary"])
    receipt = info["receipt"]
    label = receipt["label"] if receipt else "No archive receipt yet"
    return f"""<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1"><title>{esc(info['name'])}</title>
    <style>body{{background:#0b0e1d;color:#f4ecd9;max-width:720px;margin:auto;padding:5%;font:18px/1.6 system-ui;overflow-wrap:anywhere}}
    a,b,h1{{color:#e8b34b}} svg{{max-width:40%;float:right}}h1,blockquote{{font-family:Georgia,serif}}
    pre{{white-space:pre-wrap;font-size:14px}}</style>
    <div style="height:245px;background:url(/assets/lives.webp) {dict(stay=0,leap=50,later=100)[d['key']]}% 42%/300% auto;border-radius:18px;margin-bottom:22px"></div>
    <b>Novi · Fork Yourself</b><br>{esc(info['name'])} · {esc(info['at'])}
    <h1>{esc(d['name'])}</h1>{d['sweater_svg']}<b>{esc(info['base_self']['decision'])}</b>
    <p>{esc(d['source'])} · fictional scenario</p>{diary}<blockquote>{esc(d['letter'])}</blockquote>
    <p>{esc(label)}</p>
    <p>Checkpoint label · {esc(info["checkpoint"] or "not set")}<br>
    Box read-back · {esc(receipt["readback"] if receipt else "unavailable")}</p><a href="/api/timeline">Timeline JSON</a>
    <p>Base self · {esc(info['fingerprint'])}</p>
    <details><summary>base_self.json</summary><pre>{esc(json.dumps(info['base_self'], indent=2))}</pre></details></html>""".encode()


class Handler(BaseHTTPRequestHandler):
    server_version = "ForkYourself/6.0"

    def _send(self, code: int, body: bytes, content_type: str,
              cache: str = "no-cache") -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if self.path.startswith("/api/") else cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code: int, payload: dict) -> None:
        self._send(code, json.dumps(payload).encode(),
                   "application/json; charset=utf-8")

    def _file(self, path: Path, content_type: str,
              cache: str = "public, max-age=86400") -> None:
        if path.exists():
            self._send(200, path.read_bytes(), content_type, cache=cache)
        else:
            self._json(404, {"error": f"{path.name} not found"})

    def do_GET(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if route in ("/timeline", "/api/timeline") or (route == "/" and os.getenv("FY_ROLE") in ("stay", "leap")):
            try:
                info = ForkOrchestrator(DATA).timeline()
            except (ValueError, OSError, TypeError):
                self._json(503, {"error": "Maya checkpoint unavailable"})
                return
            if route == "/api/timeline":
                self._json(200, info)
            else:
                self._send(200, timeline_page(info), "text/html; charset=utf-8")
        elif route in ("/", "/index.html", "/landing.html"):
            self._file(ROOT / "index.html", "text/html; charset=utf-8",
                       cache="no-cache")
        elif route in ("/assets/mascot.webp", "/assets/lives.webp", "/assets/crossroads.webp"):
            self._file(ROOT / route[1:], "image/webp", cache="no-cache")
        elif route == "/assets/dm.woff":
            self._file(ROOT / "assets/dm.woff", "font/woff")
        elif route in ("/assets/favicon.svg", "/assets/logo.svg", "/favicon.ico"):
            self._file(ROOT / "assets" / "favicon.svg", "image/svg+xml")
        elif route == "/health":
            self._json(200, {"ok": True, "app": "fork-yourself", "version": 6})
        elif route == "/api/demo":
            preview = run_decision(seeded_demo(), enrich=False)
            preview.update(fork_orchestration=dict(mode="SIMULATED · preview", real_mode=False,
                                                   steps=[]),
                           box=dict(mode="preview-no-archive", receipts=[]))
            self._json(200, preview)
        elif route == "/api/proof":
            proof = ForkOrchestrator(DATA).proof()
            self._json(200, {"proof": proof,
                             "fork_mode": "configured · unchecked" if proof["configured"] else "SIMULATED",
                             "box_mode": "configured · unchecked" if os.getenv("BOX_CONNECTOR_UPLOAD_URL")
                             else "local-only-fallback"})
        else:
            self._json(404, {"error": "not found", "route": route})

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        if route not in ("/api/run", "/api/timeline", "/api/novi") or (
                route in ("/api/run", "/api/novi") and os.getenv("FY_ROLE") in ("stay", "leap")):
            self._json(404, {"error": "not found", "route": route})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"error": "invalid Content-Length"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._json(413, {"error": f"body must be <= {MAX_BODY_BYTES} bytes"})
            return
        try:
            raw = self.rfile.read(length) if length else b"{}"
            payload = json.loads(raw or b"{}")
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            if route == "/api/novi":
                response = turn(payload)
                if response["changed"] or response["action"] == "delay":
                    base = BaseSelf.from_dict(response["base_self"])
                    if response["delayed"]:
                        base.assumptions = ["No sales for 90 days"] + [
                            a for a in base.assumptions if "revenue" not in a.lower()
                            and a != "No sales for 90 days"][:11]
                    response["run"] = full_run(base, enrich=False)
                self._json(200, response)
                return
            if route == "/api/timeline":
                if payload:
                    raise ValueError("Workers only accept the checkpointed scenario")
                self._json(200, ForkOrchestrator(DATA).timeline(upload=True))
                return
            chosen = payload.pop("chosen_key", "later")
            if not isinstance(chosen, str) or chosen not in VALID_CHOSEN:
                raise ValueError(f"chosen_key must be one of {sorted(VALID_CHOSEN)}")
            payload.pop("persona_name", None)
            base = BaseSelf.from_dict(payload) if payload else seeded_demo()
            self._json(200, full_run(base, chosen, distributed=not payload, enrich=False))
        except (ValueError, TypeError, OverflowError):
            self._json(400, {"error": "Invalid input or unavailable checkpoint."})
        except Exception:
            self._json(500, {"error": "Run failed. Check the service configuration."})

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.address_string()} {fmt % args}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("PORT", "8080")))
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()
    ForkOrchestrator(DATA)  # Fail before serving if the role or routes are invalid.
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Fork Yourself running at http://{args.host}:{args.port}")
    print("Don't decide alone. Fork yourself.")
    server.serve_forever()


if __name__ == "__main__":
    main()

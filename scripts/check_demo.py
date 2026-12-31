"""Verify the base without login. --run also runs Maya and tests the agent."""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fork_yourself.base_self import seeded_demo
from fork_yourself.orchestrator import NAMES, fingerprint


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check(url, run):
    url = url.rstrip("/")
    local = re.fullmatch(r"http://127\.0\.0\.1:[0-9]+", url)
    require(local or re.fullmatch(r"https://fork-yourself-[a-z0-9-]+\.sprites\.app", url),
            "Use the base Sprite HTTPS origin or http://127.0.0.1:8090")

    def fetch(path, body=None, raw=False):
        data = None if body is None else json.dumps(body).encode()
        req = Request(url + path, data=data, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=55) as response:
            require(response.geturl() == url + path, "Unexpected redirect")
            return response.read() if raw else json.load(response)

    require(fetch("/health").get("version") == 6, "Expected v6")
    require(b"Run with Novi" in fetch("/", raw=True), "Base page missing")
    for name in ("crossroads.webp", "lives.webp", "mascot.webp", "dm.woff"):
        require(len(fetch("/assets/" + name, raw=True)) > 1000, "Asset missing: " + name)
    digest = fingerprint(seeded_demo())
    require(fetch("/api/timeline")["fingerprint"] == digest, "Wrong base profile")
    require(fetch("/api/proof")["proof"]["configured"], "Workers missing")
    print("OK · v6, page, art, font, Maya and base configuration")
    if not run:
        print("Read-only check. Run with --run to verify the forks, archive and chat.")
        return
    result = fetch("/api/run", {})
    execution = result["fork_orchestration"]
    print(execution["mode"])
    steps = execution["steps"]
    receipts = result["box"]["receipts"]
    require(len(steps) == len(receipts) == 3 and result["disagreement_check"]["ok"], "Incomplete run")
    require(execution["real_mode"] or local or [s["mode"] for s in steps] == ["capture", "capture", "service"],
            "Expected live endpoints or two private fork captures")
    for role, step, item in zip(NAMES, steps, receipts):
        print(role, step["status"], item["location"], "read-back", item["readback"])
        require(step["target"] == item["origin"] == NAMES[role] and step.get("fingerprint") == digest,
                "Unexpected origin or inputs for " + role)
        if not local:
            require(item["mode"] == "box-connector-gateway" and re.fullmatch("box:file:[0-9]+", item["location"])
                    and item["readback"] != "mismatch", "Box check failed for " + role)
    require(len({r["location"] for r in receipts}) == 3, "Duplicate file IDs")
    a = fetch("/api/novi", {"message": "Maximize upside"})
    b = fetch("/api/novi", {"goal": a["goal"], "message": "I have $8,000 saved", "base_self": a["base_self"]})
    require(a["pick"] == "leap" and b["pick"] == "later" and b["tests"][-1]["above_reserve"] == -5200,
            "Novi scenario failed")
    print("OK · Leap → Later · $5,200 gap")
    print("Local rehearsal only" if local else "Three Box IDs. Only 'verified' confirms a matching read-back.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("--run", action="store_true", help="May write three fictional dossiers to Box")
    args = p.parse_args()
    try:
        check(args.url, args.run)
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        sys.exit(f"CHECK FAILED · {exc}")

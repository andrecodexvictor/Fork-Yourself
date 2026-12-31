"""Coordinate three existing services. HTTP visitors cannot provision Sprites."""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from .base_self import BaseSelf, seeded_demo
from .box_client import BoxClient
from .dossiers import Dossier, TIMELINES, generate_dossier
from .sweater import sweater_svg

NAMES = {"stay": "fork-yourself-stay", "leap": "fork-yourself-leap", "later": "fork-yourself"}
LOCK = threading.Lock()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fingerprint(base):
    # Compare inputs, not display notes or derived fields that can vary by release.
    fields = BaseSelf.from_dict(base.to_dict())
    encoded = json.dumps(vars(fields), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def store_dossier(directory, base, dossier, origin, *, local=False, read_only=False):
    """Stable filenames permit Box versioning. Cache only confirmed unchanged uploads."""
    filename = f"fork-yourself-maya-{dossier.key}-dossier.md"
    content = f"Origin: {origin}\nBase self: {fingerprint(base)}\n\n" + dossier.to_markdown(base)
    box = BoxClient(directory / "box_local_fallback")
    if local:
        box.upload_url = ""
    stamp = hashlib.sha256(json.dumps([box.upload_url, box.folder_id, content]).encode()).hexdigest()
    cache = directory / (filename + ".receipt.json")
    with LOCK:
        if cache.exists() and (read_only or box.upload_url):
            saved = json.loads(cache.read_text())
            if saved["stamp"] == stamp and (read_only or saved["receipt"]["mode"] == "box-connector-gateway"):
                return dict(saved["receipt"], cached=True)
        if read_only:
            return None
        directory.mkdir(parents=True, exist_ok=True)
        (directory / filename).write_text(content, encoding="utf-8")
        receipt = box.upload_text(filename, content).to_dict()
        receipt.update(origin=origin, at=now(), cached=False)
        if receipt["readback"] == "verified":
            receipt["markdown"] = content
        if receipt["mode"] != "box-connector-gateway":
            receipt["location"] = "box_local_fallback/" + filename
        temporary = cache.with_suffix(".tmp")
        temporary.write_text(json.dumps(dict(stamp=stamp, receipt=receipt)))
        temporary.replace(cache)
    return receipt


class ForkOrchestrator:
    def __init__(self, directory=Path("data")):
        self.directory = directory
        self.key = os.getenv("FY_ROLE") or "later"
        if self.key not in NAMES:
            raise ValueError("FY_ROLE must be stay, leap or later")
        self.name = NAMES[self.key]
        self.disk = os.getenv("FY_BASE_SELF")
        self.urls = {k: os.getenv(f"FY_{k.upper()}_URL", "").rstrip("/") for k in ("stay", "leap")}
        self.checkpoint = os.getenv("FY_CHECKPOINT", "")
        self.saved = os.getenv("FY_CAPTURE_DIR", "")
        if self.saved and any(self.urls.values()):
            raise ValueError("Choose saved captures or live URLs")
        self.configured = bool(self.disk and (self.saved or all(self.urls.values())) and self.key == "later")
        if self.disk and Path(self.disk).resolve() == (directory / "base_self.json").resolve():
            raise ValueError("Separate the checkpoint from the editable scenario")
        for key, url in self.urls.items():
            if url and not re.fullmatch(
                rf"https://{NAMES[key]}-[a-z0-9-]+\.sprites\.app|http://127\.0\.0\.1:[0-9]+", url
            ):
                raise ValueError("Expected the corresponding Sprite HTTPS origin or local test port")

    def proof(self):
        return {"sprites": [{"key": k, "name": name, "kind": "base" if k == "later" else "fork",
                             "url": self.urls.get(k, "")} for k, name in NAMES.items()],
                "checkpoint": self.checkpoint, "configured": self.configured,
                "captures": bool(self.saved), "role": self.key, "disk": bool(self.disk)}

    def timeline(self, upload=False):
        """No client-supplied data enters the worker or identifies a Box file."""
        if not self.disk:
            raise ValueError("No checkpoint file configured")
        raw = json.loads(Path(self.disk).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Invalid checkpoint")
        base = BaseSelf.from_dict(raw)
        if base != seeded_demo() or not set(base.__dataclass_fields__).issubset(raw):
            raise ValueError("Expected the fictional Maya checkpoint")
        dossier = generate_dossier(base, self.key, enrich=False)
        receipt = store_dossier(self.directory, base, dossier, self.name, read_only=not upload)
        return dict(key=self.key, name=self.name, checkpoint=self.checkpoint, at=now(),
                    base_self=base.to_dict(), fingerprint=fingerprint(base),
                    dossier=dossier.to_dict(), receipt=receipt)

    def _worker(self, key):
        if key == "later":
            return self.timeline(upload=True)
        if self.saved:
            record = json.loads((Path(self.saved) / f"{key}.json").read_text())
            if not isinstance(record, dict) or not isinstance(record.get("receipt"), dict):
                raise ValueError("Bad capture")
            record["receipt"]["cached"] = True
            return record
        req = urllib.request.Request(self.urls[key] + "/api/timeline", data=b"{}",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=24) as response:
            if response.geturl() != req.full_url:
                raise ValueError("Worker redirected")
            return json.loads(response.read(128 * 1024))

    def collect(self, base, *, distributed=False, enrich=True):
        use_workers = distributed and self.configured and base == seeded_demo()
        digest = fingerprint(base)
        def one(t):
            key = t["key"]
            step = dict(key=key, target=NAMES[key], action="timeline", mode="SIMULATED",
                        status="simulated", at=now(), url="")
            if use_workers:
                try:
                    result = self._worker(key)
                    receipt = result["receipt"]
                    dossier = Dossier(**result["dossier"])
                    if not isinstance(receipt, dict) or not isinstance(dossier.scores, dict):
                        raise ValueError("Invalid worker result")
                    if set(dossier.scores) != {"upside", "downside", "reversibility",
                                               "regret", "value_of_waiting"}:
                        raise ValueError("Incomplete decision map")
                    if receipt.get("mode") == "box-connector-gateway" and not re.fullmatch(
                            r"box:file:[0-9]+", receipt.get("location", "")):
                        raise ValueError("Missing Box file ID")
                    if not all(type(v) in (float, int) and 0 <= v <= 10
                               for v in dossier.scores.values()):
                        raise ValueError("Invalid score")
                    if (result["name"] != NAMES[key] or result["key"] != key or
                            result["fingerprint"] != digest or result["base_self"] != base.to_dict()
                            or result["checkpoint"] != self.checkpoint or dossier.key != key
                            or dossier.name != t["name"] or receipt["origin"] != NAMES[key]):
                        raise ValueError("Different self or worker")
                    # Never embed HTML returned by another service.
                    dossier.sweater_svg = sweater_svg(key, t["name"], scores=dossier.scores)
                    captured = bool(self.saved and key != "later")
                    step.update(status="saved run" if captured else "alive",
                                mode="capture" if captured else "service", at=result["at"],
                                url=self.urls.get(key, ""), fingerprint=digest)
                    return dossier, receipt, step
                except (OSError, ValueError, TypeError, KeyError):
                    step["status"] = "unavailable or mismatched · local fallback"
            dossier = generate_dossier(base, key, enrich=enrich and not use_workers)
            receipt = store_dossier(self.directory / "simulation", base, dossier,
                                    "local simulation", local=True)
            return dossier, receipt, step

        with ThreadPoolExecutor(max_workers=3) as pool:
            dossiers, receipts, steps = zip(*pool.map(one, TIMELINES))
        live = sum(s["status"] == "alive" for s in steps)
        saved = sum(s["mode"] == "capture" for s in steps)
        real = live == 3 and all(url.startswith("https://") for url in self.urls.values())
        mode = ("3 Sprite services · same base self" if real else
                "SIMULATED · 3 local services" if live == 3 else
                f"PARTIAL · {live}/3 services · remaining timelines SIMULATED" if live else
                "SIMULATED · local timelines")
        if self.saved and use_workers:
            mode = ("2 saved fork runs · Later live" if saved == 2 and live == 1 else
                    f"PARTIAL · {saved} saved · {live} live · remaining timelines SIMULATED")
        modes = {r["mode"] for r in receipts}
        box = dict(mode=modes.pop() if len(modes) == 1 else "mixed", receipts=receipts)
        return list(dossiers), box, dict(mode=mode, real_mode=real, steps=steps, fingerprint=digest)

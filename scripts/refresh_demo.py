"""Refresh the embedded fictional preview without touching external services."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fork_yourself.base_self import seeded_demo
from fork_yourself.dossiers import run_decision

if __name__ == "__main__":
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    start = page.index("const SEEDED=") + len("const SEEDED=")
    end = page.index(";\nlet state=", start)
    preview = json.dumps(run_decision(seeded_demo(), enrich=False), ensure_ascii=False,
                         separators=(",", ":")).replace("</", "<\\/")
    for name in ("index.html", "landing.html"):
        (ROOT / name).write_text(page[:start] + preview + page[end:], encoding="utf-8")

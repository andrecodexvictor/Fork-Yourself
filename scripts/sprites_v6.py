"""Operator tool. Existing Sprites only. No token handling or URL visibility changes."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fork_yourself.base_self import seeded_demo
from fork_yourself.orchestrator import NAMES, fingerprint

BASE = "/home/sprite/fork-yourself/base_self.json"
CLI = os.getenv("FLYCTL", "flyctl")
ORG = os.getenv("FLY_ORG", "")
PROBE = """
from pathlib import Path
import sys
p = Path(sys.argv[1])
if sys.version_info < (3,10): raise SystemExit("Python 3.10+ required")
print('file present' if p.is_file() else 'no original file')
"""
EXPORT = """
import os, sys, json
from pathlib import Path
os.chdir(sys.argv[1])
sys.path.insert(0, os.getcwd())
from fork_yourself.orchestrator import ForkOrchestrator
from fork_yourself.base_self import seeded_demo
for key in list(os.environ):
    if key.startswith(('FY_', 'BOX_', 'FORK_YOURSELF_', 'NOVI_')):
        del os.environ[key]
os.environ.update(json.loads(sys.argv[2]))
if sys.argv[3] == 'stage':
    path = Path(os.environ['FY_BASE_SELF'])
    if not path.exists():
        seeded_demo().save(path)
worker = ForkOrchestrator(Path('data'))
if sys.argv[3] == 'validate':
    print(json.dumps({k:worker._worker(k) for k in ('stay','leap')} | {'later':worker.timeline()}))
else:
    print(json.dumps(worker.timeline(upload=sys.argv[3] == 'upload')))
"""


def fly(role, cmd, *args, capture=False):
    call = [CLI, "sprites", *cmd.split(), "-o", ORG, "-s", NAMES[role], *args]
    return subprocess.run(call, check=True, text=True, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE if capture else None).stdout


def remote(role, *args):
    return fly(role, "exec", "--no-port-forward", "--", "python3", *args, capture=True)


def bundle(target):
    files = [ROOT / n for n in ("index.html", "landing.html", "app.py")]
    files += list((ROOT / "fork_yourself").glob("*.py"))
    files += [ROOT / "assets" / n for n in ("crossroads.webp", "lives.webp", "mascot.webp",
                                           "dm.woff", "favicon.svg", "logo.svg", "OFL.txt")]
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, path.relative_to(ROOT))


def verify(record, role, label, upload):
    if (record["key"] != role or record["name"] != NAMES[role] or
            record["fingerprint"] != fingerprint(seeded_demo()) or record["checkpoint"] != label
            or record["base_self"] != seeded_demo().to_dict() or record["dossier"]["key"] != role):
        raise ValueError("Maya or role mismatch")
    if upload:
        r = record["receipt"]
        if (r["mode"] != "box-connector-gateway" or r["origin"] != NAMES[role]
                or not re.fullmatch("box:file:[0-9]+", r["location"]) or r["readback"] == "mismatch"):
            raise ValueError(f"Check {role} Box access, folder and read-back. No activation.")
        print(role, r["location"], "read-back", r["readback"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=["check", "prepare", "activate"])
    p.add_argument("--release", default="novi-v6", help="New directory name under /home/sprite")
    p.add_argument("--stage-maya", action="store_true", help="Use a new fictional profile, without ancestry claim")
    args = p.parse_args()
    if not ORG or not re.fullmatch(r"novi-v6[-a-z0-9]*", args.release):
        p.error("Set FLY_ORG and use a release name like novi-v6")
    directory = "/home/sprite/" + args.release
    if args.operation == "check":
        for role in NAMES:
            print(NAMES[role], remote(role, "-c", PROBE, BASE).strip())
        return
    connector = os.getenv("BOX_CONNECTOR_ID", "")
    folder = os.getenv("BOX_FOLDER_ID", "")
    if not re.fullmatch("[a-zA-Z0-9_-]+", connector) or not re.fullmatch("[1-9][0-9]*", folder):
        p.error("Provide BOX_CONNECTOR_ID and a dedicated numeric BOX_FOLDER_ID")
    label = "staged Maya" if args.stage_maya else os.getenv("FY_CHECKPOINT", "")
    settings = dict(FY_BASE_SELF=directory + "/maya.json" if args.stage_maya else BASE,
                    FY_CHECKPOINT=label, BOX_FOLDER_ID=folder,
                    BOX_CONNECTOR_UPLOAD_URL=f"http://sprite.internal/v1/gateway/box/{connector}/upload/files/content")
    env = {k: json.dumps(dict(settings, FY_ROLE=k)) for k in NAMES}
    if args.operation == "prepare":
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "app.zip"
            bundle(file)
            for role in NAMES:
                remote(role, "-c", "import os,sys; os.mkdir(sys.argv[1])", directory)
                fly(role, "file push", "-p", str(file), directory + "/app.zip")
                remote(role, "-m", "zipfile", "-e", directory + "/app.zip", directory)
                record = json.loads(remote(role, "-c", EXPORT, directory, env[role],
                                           "stage" if args.stage_maya else "check"))
                verify(record, role, label, False)
                print(role, "Maya verified")
            # All three disks must pass before any upload.
            ids = set()
            for role in NAMES:
                raw = remote(role, "-c", EXPORT, directory, env[role], "upload")
                record = json.loads(raw)
                verify(record, role, label, True)
                ids.add(record["receipt"]["location"])
                if role != "later":
                    export = Path(tmp) / (role + ".json")
                    export.write_text(json.dumps(record))
                    fly("later", "file push", "-p", str(export), directory + "/" + export.name)
            if len(ids) != 3:
                raise ValueError("Expected three distinct Box files")
        print("Prepared", directory, "No services replaced. Review before activate.")
        return
    settings.update(FY_ROLE="later", FY_CAPTURE_DIR=directory)
    # Read only, including the saved Later receipt. Fail before changing service.
    records = json.loads(remote("later", "-c", EXPORT, directory, json.dumps(settings), "validate"))
    for role in NAMES:
        verify(records[role], role, label, True)
    if len({r["receipt"]["location"] for r in records.values()}) != 3:
        raise ValueError("Expected three distinct Box files")
    flags = [a for k, v in settings.items() for a in ("-e", f"{k}={v}")]
    fly("later", "services register", "http", "--cwd", directory, "--port", "8080",
        *flags, "--", "python3", "app.py", "--port", "8080")
    print("Registered http on the base. Check /health and run scripts/check_demo.py.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit("Stopped: " + ("flyctl command failed" if isinstance(exc, subprocess.CalledProcessError) else str(exc)))

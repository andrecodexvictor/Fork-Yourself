"""Launch the three-service rehearsal on loopback, with no Fly, Box or model access."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from contextlib import ExitStack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fork_yourself.base_self import seeded_demo


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=8090, type=int)
    parser.add_argument("--role", choices=["stay", "leap", "later"], default="later")
    args = parser.parse_args()
    for name in list(os.environ):
        if name.startswith(("NOVI_", "FY_", "FORK_YOURSELF_", "BOX_")):
            os.environ.pop(name)
    directory = ROOT / "data" / "rehearsal" / args.role
    source = directory / "checkpoint.json"
    if not source.exists():
        seeded_demo().save(source)
    os.environ.update(FY_ROLE=args.role, FY_BASE_SELF=str(source), FY_CHECKPOINT="local fixture")
    import app
    app.DATA = directory
    with ExitStack() as stack:
        if args.role == "later":
            for role in ("stay", "leap"):
                proc = stack.enter_context(subprocess.Popen(
                    [sys.executable, __file__, "--role", role, "--port", "0"],
                    stdout=subprocess.PIPE, text=True))
                stack.callback(proc.terminate)
                port = int(proc.stdout.readline())
                os.environ[f"FY_{role.upper()}_URL"] = f"http://127.0.0.1:{port}"
        server = stack.enter_context(app.ThreadingHTTPServer(("127.0.0.1", args.port), app.Handler))
        if args.role != "later":
            print(server.server_port, flush=True)
            sys.stdout = sys.stderr
        else:
            print(f"Local rehearsal on port {server.server_port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

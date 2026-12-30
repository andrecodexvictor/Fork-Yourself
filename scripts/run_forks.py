"""Run the fictional scenario locally or on already configured services."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import full_run
from fork_yourself.base_self import seeded_demo
from fork_yourself.orchestrator import ForkOrchestrator


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true",
                        help="contact configured timeline services and request archiving")
    args = parser.parse_args()
    if args.execute and not ForkOrchestrator().configured:
        parser.error("Configure FY_BASE_SELF and both worker URLs first")
    result = full_run(seeded_demo(), distributed=args.execute)
    run = result["fork_orchestration"]
    print(result["story"])
    print("Fork mode:", run["mode"])
    for step in run["steps"]:
        print(step["target"], step["status"], step["at"])
    print("Box mode:", result["box"]["mode"])
    for item in result["box"]["receipts"]:
        print(item["origin"], item["filename"], item["label"])
    print(result["merge"]["closing_line"])
    if not result["disagreement_check"]["ok"] or (args.execute and not run["real_mode"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

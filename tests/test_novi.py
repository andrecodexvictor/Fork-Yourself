"""Agent, capture mode and deployment tests. No real services or credentials."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fork_yourself.base_self import seeded_demo
from fork_yourself.novi import turn
from fork_yourself.orchestrator import ForkOrchestrator, NAMES
from scripts import sprites_v6 as deploy


class Agent(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_preferences(self):
        for msg, pick in [("Protect savings", "stay"), ("Maximize upside", "leap"), ("Test demand", "later")]:
            result = turn({"message": msg})
            self.assertEqual(result["pick"], pick)
            self.assertEqual([r["balance"] for r in result["tests"]], [11000, 8800, 6600])

    def test_budget(self):
        for msg in ["I have $8,000 saved", "$8k", "I have 8000", "8k saved"]:
            result = turn({"message": msg, "goal": "growth"})
            self.assertEqual(result["pick"], "later")
            self.assertEqual(result["tests"][-1]["above_reserve"], -5200)
            self.assertNotIn("leap", result["ranking"])
            cut = turn(dict(result, message="Cut costs by 20%"))
            self.assertEqual(cut["base_self"]["monthly_burn_usd"], 1760)
            self.assertEqual(turn(dict(cut, message="Reset to Maya"))["base_self"], seeded_demo().to_dict())

    def test_controls(self):
        for msg in ["", "I saved $-400", "I saved -$400", "$8000 saved, $2000 spent", "$20,000,000 saved"]:
            with self.assertRaises(ValueError):
                turn({"message":msg})
        self.assertFalse(turn({"message":"Can I wait 6 months?"})["changed"])
        self.assertEqual(turn({"message":"I spend $1,800 a month"})["base_self"]["monthly_burn_usd"], 1800)
        self.assertEqual(turn({"message":"No sales for 90 days", "goal":"growth"})["pick"], "later")

    def test_unknown_message_and_inference_failure(self):
        self.assertEqual(turn({"message":"Sing a song"})["action"], "unknown")
        with patch.dict(os.environ, NOVI_MODEL_ENABLED="1", FORK_YOURSELF_LLM_URL="https://invalid.local/",
                        FORK_YOURSELF_LLM_API_KEY="fixture"), patch("urllib.request.urlopen", side_effect=OSError()):
            self.assertEqual(turn({"message":"I want safety"})["pick"], "stay")


class Deployment(unittest.TestCase):
    def test_private_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            dirs = {role: Path(tmp) / role for role in NAMES}
            calls = []
            for d in dirs.values():
                d.mkdir()

            def fly(role, command, *args, **kwargs):
                def convert(arg):
                    return arg.replace("/home/sprite", str(dirs[role]))
                if command == "file push":
                    shutil.copyfile(args[-2], convert(args[-1]))
                elif command == "exec":
                    prefix = """import io,urllib.request
def fake(req,**kwargs):
    if isinstance(req, str): raise OSError()
    return io.BytesIO(b'{"entries":[{"id":"FILEID"}]}')
urllib.request.urlopen=fake
""".replace("FILEID", str(list(NAMES).index(role)+1))
                    cmd = [sys.executable, *[convert(a) for a in args[3:]]]
                    if cmd[1] == "-c":
                        cmd[2] = prefix + cmd[2]
                    return subprocess.check_output(cmd, text=True)
                elif command == "services register":
                    self.assertEqual(role, "later")
                    calls.append(args)
                else:
                    self.fail(command)
            with patch.object(deploy, "fly", fly), patch.object(deploy, "ORG", "local"), patch.dict(
                    os.environ, {"BOX_CONNECTOR_ID":"demo", "BOX_FOLDER_ID":"123"}, clear=True):
                for phase in ["check", "prepare", "activate"]:
                    with patch.object(sys, "argv", ["sprites_v6.py", phase, "--stage-maya"]):
                        deploy.main()
            self.assertEqual(len(calls), 1)
            folder = dirs["later"] / "novi-v6"
            with patch.dict(os.environ, dict(FY_BASE_SELF=str(folder / "maya.json"), FY_CAPTURE_DIR=str(folder),
                                             FY_CHECKPOINT="staged Maya"), clear=True):
                base = ForkOrchestrator(folder / "data")
                def run():
                    return base.collect(seeded_demo(), distributed=True)[2]
                info = run()
                self.assertFalse(info["real_mode"])
                self.assertEqual([s["status"] for s in info["steps"]], ["saved run", "saved run", "alive"])
                (folder / "stay.json").write_text("{}")
                self.assertIn("PARTIAL", run()["mode"])


if __name__ == "__main__":
    unittest.main()

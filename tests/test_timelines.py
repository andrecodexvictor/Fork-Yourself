"""No external traffic: three loopback services, fixture files and an in-memory Box stub."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fork_yourself.base_self import seeded_demo
from fork_yourself.box_client import BoxClient
from fork_yourself.dossiers import assert_disagreement, generate_dossier, run_decision
from fork_yourself.orchestrator import ForkOrchestrator, fingerprint

START = """
import app, sys
from pathlib import Path
app.DATA = Path(sys.argv[1])
server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
print(server.server_port, flush=True)
server.serve_forever()
"""


def request(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(url, data=data, timeout=6) as response:
        return json.load(response)


class Timelines(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.urls = {}
        for role in ["stay", "leap", "later"]:
            directory = self.root / role
            disk = seeded_demo().save(directory / "checkpoint.json")
            env = dict(FY_BASE_SELF=str(disk), FY_ROLE=role, FY_CHECKPOINT="fixture",
                       **{f"FY_{k.upper()}_URL": url for k, url in self.urls.items()})
            proc = subprocess.Popen([sys.executable, "-c", START, str(directory)], cwd=ROOT,
                                    stdout=subprocess.PIPE, env=env)
            self.addCleanup(proc.stdout.close)
            self.addCleanup(proc.wait, 5)
            self.addCleanup(proc.terminate)
            self.urls[role] = "http://127.0.0.1:" + str(int(proc.stdout.readline()))
        self.base = self.urls["later"]

    def test_scenario_updates_do_not_reach_box_or_forks(self):
        delayed = request(self.base + "/api/novi", {"message": "No sales for 90 days"})
        leap, later = delayed["run"]["dossiers"][1:]
        self.assertIn("Nobody has paid", leap["diary"][-1]["entry"])
        self.assertNotIn("Someone paid", leap["letter"])
        self.assertIn("no buyers", later["diary"][-1]["entry"])
        result = request(self.base + "/api/novi", {"message": "$8k saved", "goal": "growth"})
        self.assertEqual(result["pick"], "later")
        self.assertIn("day 19", result["run"]["dossiers"][1]["diary"][1]["entry"])
        for url in self.urls.values():
            self.assertIsNone(request(url + "/api/timeline")["receipt"])

    def test_three_disks_and_origins(self):
        for role, url in self.urls.items():
            self.assertIsNone(request(url + "/api/timeline")["receipt"])
        result = request(self.base + "/api/run", {})
        self.assertFalse(result["fork_orchestration"]["real_mode"])
        self.assertIn("3 local services", result["share_summary"])
        for role, url in self.urls.items():
            item = request(url + "/api/timeline")
            self.assertEqual(item["key"], role)
            self.assertEqual(item["fingerprint"], fingerprint(seeded_demo()))
            self.assertEqual(item["receipt"]["origin"], item["name"])
            self.assertIn("LOCAL-ONLY", item["receipt"]["label"])
            self.assertTrue((self.root / role / item["receipt"]["filename"]).is_file())
            with urllib.request.urlopen(url + "/timeline") as page:
                self.assertIn(item["dossier"]["name"], page.read().decode())
        self.assertTrue(result["disagreement_check"]["ok"])

    def test_corrupt_fork_is_not_labeled_alive(self):
        (self.root / "leap/checkpoint.json").write_text("{}")
        result = request(self.base + "/api/run", {})
        self.assertIn("PARTIAL", result["share_summary"])
        self.assertEqual(result["fork_orchestration"]["steps"][1]["mode"], "SIMULATED")
        self.assertEqual(result["box"]["receipts"][1]["origin"], "local simulation")

    def test_edits_do_not_reach_workers(self):
        result = request(self.base + "/api/run", {"decision": "Should Maya stay?", "chosen_key": "stay"})
        self.assertEqual(result["merge"]["chosen_timeline"], "Stay")
        self.assertIn("SIMULATED", result["share_summary"])
        self.assertIn("LOCAL-ONLY", result["share_summary"])
        for url in self.urls.values():
            self.assertIsNone(request(url + "/api/timeline")["receipt"])
        with self.assertRaises(urllib.error.HTTPError) as err:
            request(self.urls["stay"] + "/api/timeline", {"decision": "custom"})
        self.assertEqual(err.exception.code, 400)


class Receipts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.url = "http://sprite.internal/v1/gateway/box/fixture/upload/files/content"
        env = patch.dict(os.environ, {"BOX_CONNECTOR_UPLOAD_URL": self.url}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.client = BoxClient(self.directory)
        self.entry = dict(id="42", type="file", name="memo.md")
        self.answer = json.dumps({"entries": [self.entry]}).encode()

    def test_order_and_readback(self):
        with patch("urllib.request.urlopen", side_effect=[io.BytesIO(self.answer), io.BytesIO(b"test")]) as mock:
            receipt = self.client.upload_text("memo.md", "test")
        req = mock.call_args_list[0].args[0]
        self.assertFalse(req.has_header("Authorization"))
        self.assertLess(req.data.index(b'name="attributes"'), req.data.index(b'name="file"'))
        self.assertEqual(receipt.location, "box:file:42")
        self.assertEqual(receipt.readback, "verified")

    def test_conflict_version_and_mismatch(self):
        body = json.dumps({"context_info": {"conflicts": self.entry}}).encode()
        exc = urllib.error.HTTPError(self.url, 409, "", {}, io.BytesIO(body))
        with patch("urllib.request.urlopen", side_effect=[exc, io.BytesIO(self.answer), io.BytesIO(b"other")]) as mock:
            receipt = self.client.upload_text("memo.md", "test")
        self.assertTrue(mock.call_args_list[1].args[0].full_url.endswith("/upload/files/42/content"))
        self.assertEqual(receipt.readback, "mismatch")

    def test_missing_id_fails_closed(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"{}")):
            receipt = self.client.upload_text("memo.md", "test")
        self.assertIn("LOCAL-ONLY", receipt.label)
        self.assertNotIn(self.url, receipt.label)
        self.assertIn("test", (self.directory / "memo.md").read_text())

    def test_same_upload_reuses_receipt(self):
        disk = seeded_demo().save(self.directory / "source.json")
        with patch.dict(os.environ, {"FY_BASE_SELF": str(disk)}):
            worker = ForkOrchestrator(self.directory)
        with patch("urllib.request.urlopen", side_effect=[io.BytesIO(b'{"entries":[{"id":"42"}]}'), OSError()]) as mock:
            receipt = worker.timeline(True)["receipt"]
            self.assertEqual(receipt["readback"], "unavailable")
            self.assertTrue(worker.timeline(True)["receipt"]["cached"])
            self.assertEqual(mock.call_count, 2)

    def test_maya_letters_and_reserve(self):
        maya = seeded_demo()
        leap = generate_dossier(maya, "leap")
        self.assertIn("$8,800", leap.diary[2]["entry"])
        self.assertIn("$2,200", leap.diary[2]["entry"])
        later = generate_dossier(maya, "later")
        self.assertIn("a customer, not my boss", later.letter)
        maya.budget_usd = 4000
        stopped = generate_dossier(maya, "leap")
        self.assertIn("reserve floor", stopped.letter)
        self.assertNotIn("invoice cleared", stopped.diary[-1]["entry"])

    def test_embedded_preview_matches_the_engine(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")
        embedded = page.split("const SEEDED=", 1)[1].split(";\nlet state=", 1)[0]
        preview = json.loads(embedded)
        self.assertEqual(preview, run_decision(seeded_demo(), enrich=False))
        self.assertIn("Novi", preview["story"])
        self.assertEqual([len(d["diary"]) for d in preview["dossiers"]], [4, 4, 4])

    def test_score_and_disagreement(self):
        base = seeded_demo()
        before = run_decision(base, enrich=False)
        base.budget_usd = 4000
        after = run_decision(base, enrich=False)
        self.assertNotEqual(before["merge"]["ugliness"], after["merge"]["ugliness"])
        for a, b in zip(before["dossiers"], after["dossiers"]):
            self.assertNotEqual(a["sweater_svg"], b["sweater_svg"])
        group = [generate_dossier(base, key) for key in ("stay", "leap", "later")]
        group[1].attacks = ["Stay: too safe", "Later: too slow"]
        self.assertFalse(assert_disagreement(group)["ok"])


if __name__ == "__main__":
    unittest.main()

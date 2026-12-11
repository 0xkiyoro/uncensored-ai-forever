import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ark import detect, runner, ui
from ark.vault import Vault

ROOT = Path(__file__).resolve().parents[1]
BODY = b"weights" * 1000


def item(path="a/model.gguf"):
    import hashlib
    return ({"id": "chat-x", "kind": "chat", "title": "X", "repo": "o/r", "revision": "c" * 40, "license": "mit"},
            [{"path": path, "size": len(BODY), "sha256": hashlib.sha256(BODY).hexdigest(), "url": "https://example/x"}])


class VaultTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.vault = Vault(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def put(self, it, files, body=BODY):
        p = self.vault.dest(it, files[0])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(body)
        return p

    def test_record_then_has_then_reload(self):
        it, files = item()
        self.assertFalse(self.vault.has(it, files))
        self.put(it, files)
        self.vault.record(it, files)
        self.assertTrue(self.vault.has(it, files))
        again = Vault(self.dir.name)
        self.assertTrue(again.has(it, files))
        self.assertEqual(again.size(), len(BODY))
        self.assertTrue(os.path.exists(os.path.join(self.dir.name, "READ-ME-FIRST.txt")))

    def test_a_new_revision_is_not_counted_as_saved(self):
        it, files = item()
        self.put(it, files)
        self.vault.record(it, files)
        self.assertFalse(self.vault.has(dict(it, revision="d" * 40), files))

    def test_verify_reports_ok_changed_and_missing(self):
        it, files = item()
        p = self.put(it, files)
        self.vault.record(it, files)
        self.assertEqual([r[2] for r in self.vault.verify()], ["ok"])
        with open(p, "r+b") as f:
            f.write(b"X")
        self.assertEqual([r[2] for r in self.vault.verify()], ["changed"])
        os.remove(p)
        self.assertEqual([r[2] for r in self.vault.verify()], ["missing"])

    def test_a_damaged_item_is_fetched_again_and_then_clean(self):
        it, files = item()
        p = self.put(it, files)
        self.vault.record(it, files)
        with open(p, "r+b") as f:
            f.write(b"X")
        self.assertTrue(self.vault.has(it, files))          # same size: only a re-read can tell
        self.vault.verify()
        self.assertFalse(Vault(self.dir.name).has(it, files))  # marked damaged, and the mark is saved
        self.put(it, files)
        self.vault.record(it, files)
        self.assertTrue(self.vault.has(it, files))
        self.assertEqual([r[2] for r in self.vault.verify()], ["ok"])

    def test_paths_cannot_leave_the_vault(self):
        it, _ = item()
        for bad in ("../x.gguf", "a/../../x.gguf", "/etc/x", "\\etc\\x", "C:\\x", "C:x", "", "."):
            with self.assertRaises(ValueError):
                self.vault.dest(it, {"path": bad})

    def test_runtimes_have_their_own_folder(self):
        p = self.vault.dest({"id": "run-ollama", "kind": "run"}, {"path": "OllamaSetup.exe"})
        self.assertEqual(os.path.relpath(p, self.dir.name), os.path.join("runtimes", "OllamaSetup.exe"))


class Small(unittest.TestCase):
    def test_parse_nvidia(self):
        self.assertEqual(detect.parse_nvidia("NVIDIA GeForce RTX 4060 Ti, 8188\nRTX A6000, 49140\n"),
                         [("NVIDIA GeForce RTX 4060 Ti", 8188 * 2 ** 20), ("RTX A6000", 49140 * 2 ** 20)])
        self.assertEqual(detect.parse_nvidia("garbage\n\n"), [])

    def test_free_disk_walks_up_to_an_existing_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertGreater(detect.free_disk(os.path.join(d, "not", "yet", "here")), 0)

    def test_machine_reports_memory_a_model_may_use(self):
        m = detect.machine()
        self.assertIn(m["os"], ("windows", "macos", "linux"))
        self.assertGreater(m["model_memory"], 0)

    def test_context_grows_with_spare_memory(self):
        gb = 2 ** 30
        self.assertEqual(runner.context_for(5 * gb, 8 * gb), 16384)
        self.assertEqual(runner.context_for(5 * gb, 6 * gb), 8192)
        self.assertEqual(runner.context_for(5 * gb, 24 * gb), 32768)

    def test_modelfile_uses_forward_slashes(self):
        text = runner.modelfile("C:\\vault\\models\\m.gguf", 8192)
        self.assertEqual(text, "FROM C:/vault/models/m.gguf\nPARAMETER num_ctx 8192\n")

    def test_sizes_are_binary(self):
        self.assertEqual(ui.size(8188 * 2 ** 20), "8.00 GB")
        self.assertEqual(ui.size(15 * 2 ** 30), "15.0 GB")
        self.assertEqual(ui.size(300 * 2 ** 20), "300 MB")


class Cli(unittest.TestCase):
    def run_ark(self, *args):
        env = dict(os.environ, NO_COLOR="1", PYTHONUTF8="1")
        return subprocess.run([sys.executable, str(ROOT / "ark.py"), *args], capture_output=True, text=True,
                              encoding="utf-8", env=env, timeout=120)

    def test_plan_json_lists_a_chat_model_first_and_downloads_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_ark("plan", "--kit", "pocket", "--to", d, "--json")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            self.assertEqual(out["kit"], "pocket")
            self.assertTrue(out["items"][0]["id"].startswith("chat-"))
            self.assertTrue(all(not i["saved"] for i in out["items"]))
            self.assertEqual(os.listdir(d), [])

    def test_budget_leaves_items_out(self):
        with tempfile.TemporaryDirectory() as d:
            out = json.loads(self.run_ark("plan", "--kit", "everything", "--budget", "8", "--to", d, "--json").stdout)
            self.assertTrue(out["left_out"])
            self.assertLessEqual(sum(i["size"] for i in out["items"]), 8 * 2 ** 30)

    def test_scan_json_and_bad_only_value(self):
        with tempfile.TemporaryDirectory() as d:
            out = json.loads(self.run_ark("scan", "--to", d, "--json").stdout)
            self.assertEqual(set(out["kits"]), {"pocket", "desk", "vault", "everything"})
            r = self.run_ark("plan", "--only", "nonsense", "--to", d)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("unknown --only value", r.stderr)

    def test_verify_and_run_explain_an_empty_vault(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.run_ark("verify", "--to", d).returncode, 2)
            r = self.run_ark("run", "--to", d)
            self.assertEqual(r.returncode, 2)
            self.assertIn("python ark.py pull", r.stderr)


if __name__ == "__main__":
    unittest.main()

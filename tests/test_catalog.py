import json
import re
import unittest
from pathlib import Path

from ark import catalog

ROOT = Path(__file__).resolve().parents[1]


class Catalog(unittest.TestCase):
    def setUp(self):
        self.cat = catalog.load()
        self.items = self.cat["items"]
        self.picks = json.loads((ROOT / "data" / "picks.json").read_text(encoding="utf-8"))

    def test_ids_are_unique_and_match_the_picks(self):
        ids = [i["id"] for i in self.items]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), {p["id"] for p in self.picks["picks"] + self.picks["runtimes"]})

    def test_every_file_has_a_size_and_a_checksum(self):
        for i in self.items:
            groups = i["files_by_os"].values() if i["source"] == "github" else i["files"]
            for f in groups:
                self.assertGreater(f["size"], 0, i["id"])
                digest = f.get("sha256") or f.get("git_sha1")
                self.assertRegex(digest, r"^[0-9a-f]{40,64}$", "%s %s" % (i["id"], f["path"]))

    def test_model_urls_are_pinned_to_a_commit_on_hugging_face(self):
        for i in self.items:
            if i["source"] != "huggingface":
                continue
            self.assertRegex(i["revision"], r"^[0-9a-f]{40}$")
            for f in catalog.files_for(i, "windows"):
                self.assertTrue(f["url"].startswith("https://huggingface.co/%s/resolve/%s/" % (i["repo"], i["revision"])))

    def test_runtime_urls_are_github_release_assets(self):
        for i in self.items:
            if i["source"] == "github":
                for os_key in ("windows", "macos", "linux"):
                    (f,) = catalog.files_for(i, os_key)
                    self.assertTrue(f["url"].startswith("https://github.com/%s/releases/download/" % i["github"]))

    def test_no_path_leaves_its_folder(self):
        for i in self.items:
            for f in (i.get("files") or list(i["files_by_os"].values())):
                self.assertFalse(f["path"].startswith(("/", "\\")) or ".." in f["path"].split("/"))

    def test_twins_point_at_real_uncensored_items(self):
        by_id = {i["id"]: i for i in self.items}
        for i in self.items:
            if i.get("twin_of"):
                self.assertTrue(by_id[i["twin_of"]]["uncensored"])
                self.assertFalse(i.get("uncensored"))

    def test_a_score_is_only_shown_for_a_tune_named_by_hand(self):
        for i in self.items:
            if "ugi" in i:
                self.assertIn(i["score_from"].lower(), [b.lower() for b in i["base_model"]])
                self.assertTrue(i["uncensored"])

    def test_chat_items_have_a_tier_and_a_build(self):
        for i in self.items:
            if i["kind"] == "chat":
                self.assertIsInstance(i["tier"], int)
                self.assertTrue(re.match(r"^I?Q\d", i["quant"]))

    def test_one_file_means_a_single_gguf(self):
        by_id = {i["id"]: i for i in self.items}
        self.assertTrue(catalog.one_file(by_id["chat-9b-free"]))
        self.assertFalse(catalog.one_file(by_id["chat-35b-free"]))
        self.assertFalse(catalog.one_file(by_id["run-ollama"]))


if __name__ == "__main__":
    unittest.main()

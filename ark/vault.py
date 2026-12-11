"""The vault folder: where files go, what is in it, and whether it is still intact."""
import datetime as dt
import json
import os

from . import fetch

MANIFEST = "manifest.json"
NOTE = """THIS FOLDER IS YOUR VAULT

Everything here was downloaded from public pages, checked against the publisher's
checksum, and listed in manifest.json with its source and licence.

Nothing in this folder needs the internet to work.

  models/     one folder per model, named as in manifest.json
  runtimes/   the installer for the program that runs the chat models

Check that every file is still intact:      python ark.py verify --to "{root}"
Run the chat model with no internet:        python ark.py run --to "{root}"

Copy this folder to an external drive and it works from there too.
"""


def default_root():
    return os.environ.get("ARK_VAULT") or os.path.join(os.path.expanduser("~"), "ark-vault")


class Vault:
    def __init__(self, root):
        self.root = os.path.abspath(os.path.expanduser(root))
        self.path = os.path.join(self.root, MANIFEST)
        self.data = {"schema": 1, "items": {}}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self.data = json.load(f)

    def dest(self, item, f):
        """Absolute path for one file of one item. Paths from the catalog cannot leave the vault."""
        folder = "runtimes" if item["kind"] == "run" else os.path.join("models", item["id"])
        base = os.path.abspath(os.path.join(self.root, folder))
        raw = f["path"]
        full = os.path.abspath(os.path.join(base, os.path.normpath(raw)))
        rooted = raw.startswith(("/", "\\")) or ":" in raw or os.path.isabs(raw)
        if rooted or full == base or os.path.commonpath([full, base]) != base:
            raise ValueError("unsafe path in catalog: %r" % raw)
        return full

    def has(self, item, files):
        """True when the manifest lists this item at this revision and every file is on disk."""
        rec = self.data["items"].get(item["id"])
        if not rec or rec.get("damaged") or rec.get("revision") != (item.get("revision") or item.get("version")):
            return False
        return all(os.path.exists(self.dest(item, f)) and os.path.getsize(self.dest(item, f)) == f["size"] for f in files)

    def record(self, item, files):
        self.data["items"][item["id"]] = {
            "title": item["title"], "kind": item["kind"], "source": item.get("repo") or item.get("github"),
            "revision": item.get("revision") or item.get("version"), "license": item.get("license"),
            "uncensored": bool(item.get("uncensored")), "saved": dt.date.today().isoformat(),
            "files": [{k: f[k] for k in ("path", "size", "sha256", "git_sha1", "url") if k in f} for f in files],
        }
        self.save()

    def save(self):
        os.makedirs(self.root, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)
        note = os.path.join(self.root, "READ-ME-FIRST.txt")
        with open(note, "w", encoding="utf-8") as f:
            f.write(NOTE.format(root=self.root))

    def size(self):
        return sum(f["size"] for rec in self.data["items"].values() for f in rec["files"])

    def verify(self, on_file=None):
        """Re-read every file. Returns [(item id, path, 'ok' | 'missing' | 'changed')].

        An item with a bad file is marked damaged in the manifest, so the next pull fetches
        that file again and leaves the intact ones alone.
        """
        out = []
        for iid, rec in sorted(self.data["items"].items()):
            bad_before = bool(rec.get("damaged"))
            rec.pop("damaged", None)
            for f in rec["files"]:
                p = self.dest({"id": iid, "kind": rec["kind"]}, f)
                if not os.path.exists(p):
                    state = "missing"
                else:
                    state = "ok" if fetch.hash_file(p, f["size"], f.get("sha256"), f.get("git_sha1")) else "changed"
                out.append((iid, f["path"], state))
                if state != "ok":
                    rec["damaged"] = True
                if on_file:
                    on_file(iid, f["path"], state)
            if bool(rec.get("damaged")) != bad_before:
                self.save()
        return out

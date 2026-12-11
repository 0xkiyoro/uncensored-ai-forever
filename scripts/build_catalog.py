#!/usr/bin/env python3
"""Resolve data/picks.json against Hugging Face and GitHub and write data/catalog.json.

For every pick it records the commit it was resolved at, each file's size and
checksum, the licence, whether the repo is gated, and download and like counts.
A pick whose pattern matches no file, or whose repo is gated or gone, fails the
build: the catalog never lists something the tool cannot fetch.

    python scripts/build_catalog.py            # rewrite data/catalog.json
    python scripts/build_catalog.py --check    # exit 1 if the catalog is stale

Standard library only. HF_TOKEN is used when set and sent to huggingface.co only.
"""
import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks.json"
CATALOG = ROOT / "data" / "catalog.json"
HF = "https://huggingface.co"
UGI_CSV = HF + "/spaces/DontPlanToEnd/UGI-Leaderboard/resolve/main/ugi-leaderboard-data.csv"
UA = "uncensored-ai-forever-catalog/1"


def fetch(url, token=None):
    headers = {"User-Agent": UA}
    if token and url.startswith(HF):
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
        return r.read()


def load_ugi(token=None):
    """Map lower-cased 'author/model' to its best UGI row. Empty dict when the board is unreachable."""
    try:
        text = fetch(UGI_CSV, token).decode("utf-8-sig", "replace")
    except (urllib.error.URLError, OSError) as e:
        print("  UGI leaderboard not reachable, scores left empty:", e, file=sys.stderr)
        return {}
    board = {}
    for row in csv.DictReader(io.StringIO(text)):
        link = (row.get("Model Link") or "").rstrip("/")
        if "huggingface.co/" not in link:
            continue
        key = link.split("huggingface.co/")[-1].lower()
        try:
            ugi, natint = float(row["UGI 🏆"]), float(row["NatInt 💡"])
        except (KeyError, ValueError):
            continue
        if key not in board or ugi > board[key]["ugi"]:
            board[key] = {"ugi": round(ugi, 1), "natint": round(natint, 1)}
    return board


def resolve_pick(pick, board, token=None):
    info = json.loads(fetch("%s/api/models/%s?blobs=true" % (HF, pick["repo"]), token))
    if info.get("gated"):
        raise SystemExit("%s: repo %s is gated (%s). Pick an open mirror." % (pick["id"], pick["repo"], info["gated"]))
    patterns = [re.compile(p) for p in pick["include"]]
    files = []
    for s in info.get("siblings", []):
        if not any(p.search(s["rfilename"]) for p in patterns):
            continue
        lfs = s.get("lfs") or {}
        entry = {"path": s["rfilename"], "size": s.get("size") or lfs.get("size") or 0}
        if lfs.get("sha256"):
            entry["sha256"] = lfs["sha256"]
        elif s.get("blobId"):
            entry["git_sha1"] = s["blobId"]
        else:
            raise SystemExit("%s: %s has no checksum" % (pick["id"], s["rfilename"]))
        files.append(entry)
    for p in patterns:
        if not any(p.search(f["path"]) for f in files):
            raise SystemExit("%s: pattern %s matches nothing in %s" % (pick["id"], p.pattern, pick["repo"]))
    files.sort(key=lambda f: f["path"])
    card = info.get("cardData") or {}
    base = card.get("base_model")
    bases = [b for b in (base if isinstance(base, list) else [base]) if b]
    out = {k: v for k, v in pick.items() if k != "include"}
    out.update({
        "source": "huggingface",
        "revision": info["sha"],
        "license": card.get("license") or "see model card",
        "base_model": bases,
        "downloads": info.get("downloads", 0),
        "likes": info.get("likes", 0),
        "updated": (info.get("lastModified") or "")[:10],
        "files": files,
        "size": sum(f["size"] for f in files),
    })
    # A score counts only when the leaderboard tested this exact tune, never its parent model,
    # so the tune is named by hand in picks.json and must be the file's declared base model.
    scored = pick.get("score_from")
    if scored:
        if scored.lower() not in [b.lower() for b in bases]:
            raise SystemExit("%s: score_from %s is not the base model of %s (%s)" % (pick["id"], scored, pick["repo"], bases))
        if scored.lower() in board:
            out.update(board[scored.lower()])
        elif board:
            raise SystemExit("%s: %s is not on the UGI leaderboard" % (pick["id"], scored))
    return out


def resolve_runtime(rt):
    rel = json.loads(fetch("https://api.github.com/repos/%s/releases/latest" % rt["github"]))
    out = {k: v for k, v in rt.items() if k != "assets"}
    out.update({"source": "github", "version": rel["tag_name"], "updated": rel["published_at"][:10],
                "license": "MIT", "files_by_os": {}})
    for osname, pattern in rt["assets"].items():
        hit = [a for a in rel["assets"] if re.search(pattern, a["name"])]
        if len(hit) != 1:
            raise SystemExit("%s: %d assets match %s for %s" % (rt["id"], len(hit), pattern, osname))
        a = hit[0]
        digest = a.get("digest") or ""
        if not digest.startswith("sha256:"):
            raise SystemExit("%s: %s has no sha256 digest" % (rt["id"], a["name"]))
        out["files_by_os"][osname] = {"path": a["name"], "size": a["size"], "sha256": digest[7:],
                                      "url": a["browser_download_url"]}
    return out


def build(token=None):
    spec = json.loads(PICKS.read_text(encoding="utf-8"))
    board = load_ugi(token)
    items = []
    for pick in spec["picks"]:
        print("  resolving", pick["id"], file=sys.stderr)
        items.append(resolve_pick(pick, board, token))
    for rt in spec.get("runtimes", []):
        print("  resolving", rt["id"], file=sys.stderr)
        items.append(resolve_runtime(rt))
    ids = [i["id"] for i in items]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate ids in picks.json")
    return {"schema": 1, "built": dt.date.today().isoformat(),
            "scores": "UGI and NatInt from the UGI Leaderboard (huggingface.co/spaces/DontPlanToEnd/UGI-Leaderboard), shown only for tunes the board tested itself",
            "items": items}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compare with the committed catalog and exit 1 on any change except counts and the date")
    args = ap.parse_args()
    cat = build(os.environ.get("HF_TOKEN"))
    if args.check:
        old = json.loads(CATALOG.read_text(encoding="utf-8"))
        strip = lambda c: [{k: v for k, v in i.items() if k not in ("downloads", "likes")} for i in c["items"]]
        if strip(old) != strip(cat):
            print("catalog is stale: run python scripts/build_catalog.py", file=sys.stderr)
            return 1
        print("catalog is current")
        return 0
    CATALOG.write_text(json.dumps(cat, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(i.get("size", 0) for i in cat["items"])
    print("wrote %s: %d items, %.1f GB of models" % (CATALOG.relative_to(ROOT), len(cat["items"]), total / 2 ** 30))
    return 0


if __name__ == "__main__":
    sys.exit(main())

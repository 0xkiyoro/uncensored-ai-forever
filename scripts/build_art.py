#!/usr/bin/env python3
"""Render the README images from assets/src/*.html with headless Chrome.

The numbers on the images come from data/catalog.json and from a real `ark.py scan`
on this machine, written to assets/src/data.js first. Needs Chrome or Chromium:

    python scripts/build_art.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ark import catalog, plan, ui  # noqa: E402

SRC = ROOT / "assets" / "src"
GB = 2 ** 30
SHOTS = [("hero.html?t=dark", "hero-dark.png", 1280, 504), ("hero.html?t=light", "hero-light.png", 1280, 504),
         ("flow.html?t=dark", "flow-dark.png", 1280, 272), ("flow.html?t=light", "flow-light.png", 1280, 272),
         ("scan.html", "scan.png", 1280, 0)]


def chrome():
    for c in (os.environ.get("CHROME"), shutil.which("chrome"), shutil.which("chromium"), shutil.which("google-chrome"),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if c and os.path.exists(c):
            return c
    sys.exit("Chrome not found. Set CHROME to its path.")


def data():
    cat = catalog.load()
    items = cat["items"]
    m = {"os": "windows", "gpu": "x", "vram": 8 * GB, "ram": 32 * GB, "where": "graphics card", "model_memory": 8 * GB}
    vault = plan.kit_items(plan.ordered(items, m), "vault")
    scan = subprocess.run([sys.executable, str(ROOT / "ark.py"), "scan", "--to", "C:/ark-vault" if os.name == "nt" else "/ark-vault"],
                          capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, NO_COLOR="1", PYTHONUTF8="1")).stdout
    return {
        "items": len(items),
        "unc": sum(1 for i in items if i.get("uncensored")),
        "files": sum(len(catalog.files_for(i, "windows")) for i in items),
        "total": ui.size(sum(catalog.item_size(i, "windows") for i in items)),
        "vault_size": ui.size(plan.total(vault, "windows")),
        "vault": [{"kind": catalog.KINDS[i["kind"]], "title": i["title"], "free": bool(i.get("uncensored")),
                   "size": ui.size(catalog.item_size(i, "windows"))} for i in vault],
        "scan": "\n".join(line.rstrip() for line in scan.strip().splitlines()),
    }


def main():
    d = data()
    (SRC / "data.js").write_text("window.ART = %s;\n" % json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    exe = chrome()
    scan_h = 26 * 2 + 38 + 18 + 20 + int(len(d["scan"].splitlines()) * 14.6 * 1.62) + 6
    with tempfile.TemporaryDirectory() as profile:
        for page, out, w, h in SHOTS:
            h = h or scan_h
            subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--user-data-dir=" + profile,
                            "--allow-file-access-from-files", "--window-size=%d,%d" % (w, h), "--force-device-scale-factor=2",
                            "--virtual-time-budget=2500", "--screenshot=" + str(ROOT / "assets" / out),
                            (SRC / page.split("?")[0]).as_uri() + ("?" + page.split("?")[1] if "?" in page else "")],
                           check=True, capture_output=True)
            print("wrote assets/" + out)
    return 0


if __name__ == "__main__":
    sys.exit(main())

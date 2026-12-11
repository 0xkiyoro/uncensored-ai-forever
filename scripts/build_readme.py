#!/usr/bin/env python3
"""Rewrite the generated tables in README.md from data/catalog.json.

Every number in those tables comes from the catalog and the planner, so the README cannot
drift from what the tool does. Run after scripts/build_catalog.py:

    python scripts/build_readme.py            # rewrite README.md
    python scripts/build_readme.py --check    # exit 1 if README.md is out of date
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ark import catalog, plan, ui  # noqa: E402

GB = 2 ** 30
README = ROOT / "README.md"


def mach(vram_gb=0, ram_gb=16):
    mem = vram_gb * GB if vram_gb else int(ram_gb * GB * 0.5)
    return {"os": "windows", "gpu": "x" if vram_gb else None, "vram": vram_gb * GB, "ram": ram_gb * GB,
            "where": "graphics card" if vram_gb else "processor", "model_memory": mem}


def link(item):
    if item["source"] == "github":
        return "[%s](https://github.com/%s/releases/tag/%s)" % (item["github"], item["github"], item["version"])
    return "[%s](https://huggingface.co/%s)" % (item["repo"], item["repo"])


def score(item):
    return "%.1f / %.1f" % (item["ugi"], item["natint"]) if item.get("ugi") else ""


def cards(items):
    rows = ["| Your machine | Runs now | Build | File | UGI / NatInt |", "|---|---|---|---|---|"]
    cases = [("No graphics card, 16 GB memory", mach(ram_gb=16))] + [
        ("%d GB graphics card" % v, mach(vram_gb=v)) for v in (6, 8, 12, 16, 24)]
    for label, m in cases:
        i = plan.run_now(items, m)
        note = "" if m["vram"] else " (on the processor)"
        rows.append("| %s | %s%s | %s | %s | %s |" % (label, i["title"], note, i["quant"], ui.size(i["size"]), score(i)))
    return "\n".join(rows)


def kits(items):
    m = mach(vram_gb=8)
    order = plan.ordered(items, m)
    rows = ["| Kit | Size | Adds |", "|---|---|---|"]
    prev = set()
    for kit in plan.KITS:
        its = plan.kit_items(order, kit)
        new = [i["title"] for i in its if i["id"] not in prev]
        prev = {i["id"] for i in its}
        rows.append("| `%s` | %s | %s |" % (kit, ui.size(plan.total(its, "windows")), ", ".join(new)))
    return "\n".join(rows)


def table(items):
    rows = ["| What | For | Size | Licence | UGI / NatInt | Source |", "|---|---|---|---|---|---|"]
    for i in sorted(items, key=lambda i: not i.get("uncensored")):
        name = ("**%s** · uncensored" % i["title"]) if i.get("uncensored") else i["title"]
        rows.append("| %s | %s | %s | %s | %s | %s |" % (name, catalog.KINDS[i["kind"]], ui.size(catalog.item_size(i, "windows")),
                                                       i.get("license") or "", score(i), link(i)))
    return "\n".join(rows)


def facts(cat):
    items = cat["items"]
    free = [i for i in items if i["kind"] == "chat" and i.get("uncensored")]
    files = sum(len(catalog.files_for(i, "windows")) for i in items)
    unc = [i for i in items if i.get("uncensored")]
    return "%d uncensored models: %d chat builds from %dB to %dB parameters, plus code and images. %d items and %d files in all, %s. Catalog built %s." % (
        len(unc), len(free), min(i["params_b"] for i in free), max(i["params_b"] for i in free),
        len(items), files, ui.size(sum(catalog.item_size(i, "windows") for i in items)), cat["built"])


def render(text, cat):
    blocks = {"cards": cards(cat["items"]), "kits": kits(cat["items"]), "catalog": table(cat["items"]), "facts": facts(cat)}
    for name, body in blocks.items():
        pattern = re.compile(r"(<!-- %s:start -->\n).*?(<!-- %s:end -->)" % (name, name), re.S)
        if not pattern.search(text):
            raise SystemExit("README.md has no %s markers" % name)
        text = pattern.sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)
    return text


def main():
    old = README.read_text(encoding="utf-8")
    new = render(old, catalog.load())
    if "--check" in sys.argv:
        if old != new:
            print("README.md is out of date: run python scripts/build_readme.py", file=sys.stderr)
            return 1
        print("README.md is current")
        return 0
    README.write_text(new, encoding="utf-8", newline="\n")
    print("README.md tables rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())

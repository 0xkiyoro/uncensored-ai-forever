"""Command line: python ark.py [scan | list | plan | pull | verify | status | run]."""
import argparse
import json
import os
import sys
import time
import urllib.error

from . import __version__, catalog, detect, fetch, plan, runner, ui
from .vault import Vault, default_root


class Progress:
    """One line that updates in place on a terminal, and stays quiet in a pipe."""

    def __init__(self, label, already=0):
        self.label, self.t0, self.last, self.start_bytes = label, time.time(), 0.0, already
        self.tty = sys.stdout.isatty()

    def __call__(self, done, total):
        now = time.time()
        if not self.tty or (now - self.last < 0.25 and done < total):
            return
        self.last = now
        speed = (done - self.start_bytes) / max(now - self.t0, 0.001)
        eta = (total - done) / speed if speed > 0 else 0
        line = "  %-38s %5.1f%%  %s of %s  %s/s  %dm left" % (
            self.label[:38], 100.0 * done / max(total, 1), ui.size(done), ui.size(total), ui.size(speed), eta // 60)
        sys.stdout.write("\r" + line[:118].ljust(118))
        sys.stdout.flush()

    def end(self):
        if self.tty:
            sys.stdout.write("\r" + " " * 118 + "\r")


def describe(mach):
    if mach["gpu"] and mach["vram"]:
        return "%s, %s graphics memory, %s memory" % (mach["gpu"], ui.size(mach["vram"]), ui.size(mach["ram"]))
    if mach["gpu"]:
        return "%s, %s unified memory" % (mach["gpu"], ui.size(mach["ram"]))
    return "no supported graphics card, %s memory (models run on the processor)" % ui.size(mach["ram"])


def setup(args):
    """Everything a command needs: machine, catalog, fill order, vault, free space."""
    mach = detect.machine()
    cat = catalog.load()
    order = plan.ordered(cat["items"], mach)
    vault = Vault(args.to or default_root())
    free = detect.free_disk(vault.root)
    return mach, cat, order, vault, free


def choose(args, mach, order, free):
    """The items this run is about, after --kit, --only and --budget. Returns (kit, items, dropped)."""
    kit = args.kit or plan.best_kit(order, mach, free) or "pocket"
    its = plan.kit_items(order, kit)
    if args.only:
        wanted = {k.strip() for k in args.only.split(",")}
        unknown = wanted - set(catalog.KINDS)
        if unknown:
            raise SystemExit("unknown --only value: %s. Choose from: %s" % (", ".join(sorted(unknown)), ", ".join(catalog.KINDS)))
        its = [i for i in its if i["kind"] in wanted]
    dropped = []
    if args.budget:
        its, dropped = plan.trim(its, mach["os"], int(args.budget * ui.GB))
    return kit, its, dropped


def score(item):
    return "UGI %.1f" % item["ugi"] if item.get("ugi") else ""


def show_plan(mach, vault, kit, its, dropped, free):
    first = its[0] if its and its[0]["kind"] == "chat" else None
    rows = []
    for n, i in enumerate(its, 1):
        files = catalog.files_for(i, mach["os"])
        state = ui.green("saved") if vault.has(i, files) else "to fetch"
        tag = ui.yellow("uncensored") if i.get("uncensored") else ""
        rows.append([str(n), i["title"], catalog.KINDS[i["kind"]], ui.size(catalog.item_size(i, mach["os"])), tag, score(i), state])
    ui.table(rows, ["#", "what", "for", "size", "", "", ""])
    todo = [i for i in its if not vault.has(i, catalog.files_for(i, mach["os"]))]
    ui.say()
    ui.say("kit %s: %s" % (ui.bold(kit), plan.KIT_BLURB[kit]))
    ui.say("to fetch %s of %s, free on that drive %s, vault %s" % (
        ui.bold(ui.size(plan.total(todo, mach["os"]))), ui.size(plan.total(its, mach["os"])), ui.size(free), vault.root))
    if first:
        fits = catalog.need(first) <= mach["model_memory"]
        ui.say("runs now: %s %s" % (ui.bold(first["title"]), "fully on your " + mach["where"] if fits
                                    else ui.yellow("on the processor: it works, slowly")))
    if dropped:
        ui.say(ui.dim("left out by --budget: " + ", ".join(i["title"] for i in dropped)))
    return todo


def cmd_scan(args):
    mach, cat, order, vault, free = setup(args)
    first = plan.run_now(cat["items"], mach)
    if args.json:
        print(json.dumps({"machine": mach, "free_disk": free, "run_now": first and first["id"],
                          "kits": {k: plan.total(plan.kit_items(order, k), mach["os"]) for k in plan.KITS},
                          "best_kit": plan.best_kit(order, mach, free)}, indent=1))
        return 0
    ui.say(ui.bold("this machine: ") + describe(mach))
    ui.say("free on the vault drive: %s (%s)" % (ui.size(free), vault.root))
    ui.say()
    rows = []
    for i in sorted((i for i in cat["items"] if i["kind"] == "chat" and i.get("uncensored")), key=lambda i: i["tier"]):
        ok = catalog.need(i) <= mach["model_memory"]
        mark = ui.green("fits") if ok else ui.dim("too big for fast memory")
        pick = ui.bold("<- runs now") if first and i["id"] == first["id"] else ""
        rows.append([i["title"], i["quant"], ui.size(i["size"]), "needs " + ui.size(catalog.need(i)), score(i), mark, pick])
    ui.table(rows, ["uncensored chat model", "build", "file", "memory", "", "", ""])
    ui.say()
    best = plan.best_kit(order, mach, free)
    rows = [[k, ui.size(plan.total(plan.kit_items(order, k), mach["os"])), plan.KIT_BLURB[k],
             ui.bold("<- fits your disk") if k == best else ""] for k in plan.KITS]
    ui.table(rows, ["kit", "size", "what is in it", ""])
    return 0


def cmd_list(args):
    cat = catalog.load()
    os_key = detect.os_key()
    if args.json:
        print(json.dumps(cat["items"], indent=1, ensure_ascii=False))
        return 0
    rows = []
    for i in cat["items"]:
        src = i.get("repo") or i.get("github")
        rows.append([i["id"], i["title"], catalog.KINDS[i["kind"]], ui.size(catalog.item_size(i, os_key)),
                     i.get("license") or "", score(i), src])
    ui.table(rows, ["id", "what", "for", "size", "licence", "", "source"])
    ui.say()
    ui.say(ui.dim("catalog built %s. %s." % (cat["built"], cat["scores"])))
    return 0


def cmd_plan(args):
    mach, cat, order, vault, free = setup(args)
    kit, its, dropped = choose(args, mach, order, free)
    if args.json:
        print(json.dumps({"kit": kit, "vault": vault.root, "free_disk": free,
                          "items": [{"id": i["id"], "size": catalog.item_size(i, mach["os"]),
                                     "saved": vault.has(i, catalog.files_for(i, mach["os"]))} for i in its],
                          "left_out": [i["id"] for i in dropped]}, indent=1))
        return 0
    ui.say(ui.bold("this machine: ") + describe(mach))
    ui.say()
    show_plan(mach, vault, kit, its, dropped, free)
    return 0


def pull(mach, vault, its, token):
    """Fetch every missing file of every item. Returns the number of items that failed."""
    failed = 0
    for n, item in enumerate(its, 1):
        files = catalog.files_for(item, mach["os"])
        if vault.has(item, files):
            ui.say("%s %s" % (ui.green("saved    "), item["title"]))
            continue
        ui.say("%s %s (%d of %d, %s)" % (ui.bold("fetching "), item["title"], n, len(its), ui.size(sum(f["size"] for f in files))))
        try:
            for f in files:
                dest = vault.dest(item, f)
                if os.path.exists(dest) and fetch.hash_file(dest, f["size"], f.get("sha256"), f.get("git_sha1")):
                    continue
                part = dest + ".part"
                bar = Progress(os.path.basename(f["path"]), os.path.getsize(part) if os.path.exists(part) else 0)
                try:
                    fetch.download(f["url"], dest, f["size"], f.get("sha256"), f.get("git_sha1"), token=token, progress=bar)
                finally:
                    bar.end()
            vault.record(item, files)
            ui.say("%s %s" % (ui.green("verified "), item["title"]))
        except KeyboardInterrupt:
            ui.say()
            ui.say("stopped. Run the same command again and it continues from where it stopped.")
            raise SystemExit(130)
        except (fetch.ChecksumError, urllib.error.URLError, OSError) as e:
            failed += 1
            ui.err("%s: %s" % (item["title"], e))
    return failed


def cmd_pull(args):
    mach, cat, order, vault, free = setup(args)
    kit, its, dropped = choose(args, mach, order, free)
    ui.say(ui.bold("this machine: ") + describe(mach))
    ui.say()
    todo = show_plan(mach, vault, kit, its, dropped, free)
    need = plan.total(todo, mach["os"])
    if not todo:
        ui.say(ui.green("nothing to fetch: the vault already holds this kit."))
        return 0
    if need > free - ui.GB:
        ui.err("this needs %s and the drive has %s free. Use --budget, a smaller --kit, or --to another drive." % (ui.size(need), ui.size(free)))
        return 2
    ui.say()
    if not ui.ask("Download %s to %s?" % (ui.size(need), vault.root), assume_yes=args.yes):
        ui.say("nothing downloaded.")
        return 0
    failed = pull(mach, vault, its, os.environ.get("HF_TOKEN"))
    ui.say()
    ui.say("vault: %s, %d items, %s" % (vault.root, len(vault.data["items"]), ui.size(vault.size())))
    if failed:
        ui.err("%d item(s) failed. Run the same command again to retry only those." % failed)
        return 1
    if any(rec["kind"] in ("chat", "code") for rec in vault.data["items"].values()):
        ui.say("next: " + ui.bold("python ark.py run") + " to chat with no internet.")
    ui.say("any time: " + ui.bold("python ark.py verify") + " re-checks every file.")
    return 0


def cmd_verify(args):
    vault = Vault(args.to or default_root())
    if not vault.data["items"]:
        ui.err("no vault at %s yet. Run: python ark.py pull" % vault.root)
        return 2

    def show(iid, path, state):
        if not args.json:
            ui.say("%s %s/%s" % (ui.green("ok      ") if state == "ok" else ui.red(state.ljust(8)), iid, path))

    res = vault.verify(show)
    bad = [r for r in res if r[2] != "ok"]
    if args.json:
        print(json.dumps({"vault": vault.root, "files": len(res), "bad": [list(r) for r in bad]}, indent=1))
    else:
        ui.say()
        ui.say("%d files checked, %s" % (len(res), ui.green("all intact") if not bad else ui.red("%d need a new download: run python ark.py pull" % len(bad))))
    return 1 if bad else 0


def cmd_status(args):
    vault = Vault(args.to or default_root())
    if args.json:
        print(json.dumps({"vault": vault.root, "size": vault.size(), "items": vault.data["items"]}, indent=1, ensure_ascii=False))
        return 0
    if not vault.data["items"]:
        ui.say("no vault at %s yet. Run: python ark.py pull" % vault.root)
        return 0
    rows = [[iid, rec["title"], catalog.KINDS.get(rec["kind"], rec["kind"]), ui.size(sum(f["size"] for f in rec["files"])),
             rec.get("license") or "", rec["saved"]] for iid, rec in vault.data["items"].items()]
    ui.table(rows, ["id", "what", "for", "size", "licence", "saved"])
    ui.say()
    ui.say("vault: %s, %d items, %s" % (vault.root, len(rows), ui.size(vault.size())))
    return 0


def cmd_run(args):
    mach, cat, order, vault, free = setup(args)
    by_id = {i["id"]: i for i in cat["items"]}
    saved = [by_id[i] for i in vault.data["items"] if i in by_id and by_id[i]["kind"] in ("chat", "code")]
    if args.model:
        item = by_id.get(args.model)
        if not item or item not in saved:
            ui.err("%s is not in the vault. Saved chat models: %s" % (args.model, ", ".join(i["id"] for i in saved) or "none"))
            return 2
    else:
        fits = [i for i in saved if i.get("uncensored") and catalog.one_file(i) and catalog.need(i) <= mach["model_memory"]]
        pool = fits or [i for i in saved if catalog.one_file(i)]
        if not pool:
            ui.err("no chat model in the vault yet. Run: python ark.py pull")
            return 2
        item = max(fits, key=lambda i: i["tier"]) if fits else min(pool, key=lambda i: i["size"])
    files = catalog.files_for(item, mach["os"])
    first = vault.dest(item, files[0])
    if not catalog.one_file(item):
        ui.say("%s is a %d-part file. Ollama loads single files, so run it with llama.cpp:" % (item["title"], len(files)))
        ui.say("  llama-server -m \"%s\" -c 16384" % first)
        return 0
    exe = runner.find_ollama()
    if not exe:
        rt = by_id.get("run-ollama")
        f = rt and catalog.files_for(rt, mach["os"])
        local = f and vault.dest(rt, f[0])
        ui.say("Ollama is not installed on this machine.")
        if local and os.path.exists(local):
            ui.say("Your vault has the installer, no internet needed: " + ui.bold(local))
        else:
            ui.say("Save its installer into the vault: python ark.py pull --only run")
        ui.say("Install it, then run this command again.")
        return 2
    ctx = runner.context_for(item["size"], mach["model_memory"])
    ui.say("handing %s to Ollama as %s, conversation length %d tokens" % (ui.bold(item["title"]), ui.bold(runner.NAME), ctx))
    ok, out = runner.create(exe, first, ctx, os.path.join(vault.root, "modelfiles"))
    if not ok:
        ui.err("Ollama could not load the file:\n" + out)
        return 1
    ui.say(ui.green("ready.") + " Chat with it, online or not: " + ui.bold("ollama run " + runner.NAME))
    return 0


def cmd_all(args):
    """No command given: show the machine and the plan, ask once, download, then set up the chat model."""
    code = cmd_pull(args)
    if code == 0 and Vault(args.to or default_root()).data["items"] and ui.ask("Set up the chat model in Ollama now?", assume_yes=args.yes):
        ui.say()
        return cmd_run(args)
    return code


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--to", metavar="FOLDER", help="vault folder (default: ~/ark-vault, or $ARK_VAULT). Point it at an external drive.")
    common.add_argument("--kit", choices=plan.KITS, help="how much to keep (default: the largest kit that fits the free space)")
    common.add_argument("--budget", type=float, metavar="GB", help="stop adding items past this many GB")
    common.add_argument("--only", metavar="KINDS", help="comma list of: " + ", ".join(catalog.KINDS))
    common.add_argument("--yes", action="store_true", help="answer yes to every question")
    common.add_argument("--json", action="store_true", help="machine-readable output, for coding agents")
    ap = argparse.ArgumentParser(prog="ark", parents=[common],
                                 description="Uncensored AI models on your own disk, checked and ready to run offline, for good.")
    ap.add_argument("--version", action="version", version="ark " + __version__)
    sub = ap.add_subparsers(dest="cmd")
    for name, fn, text in (("scan", cmd_scan, "show this machine, what fits it and how big each kit is"),
                           ("list", cmd_list, "show the whole catalog"),
                           ("plan", cmd_plan, "show what would be downloaded, and download nothing"),
                           ("pull", cmd_pull, "download and verify"),
                           ("verify", cmd_verify, "re-check every saved file against its checksum"),
                           ("status", cmd_status, "show what the vault holds"),
                           ("run", cmd_run, "set up a saved chat model in Ollama")):
        p = sub.add_parser(name, parents=[common], help=text)
        p.set_defaults(fn=fn)
        if name == "run":
            p.add_argument("--model", metavar="ID", help="catalog id of a saved chat model (default: the best one that fits)")
    args = ap.parse_args(argv)
    if not hasattr(args, "model"):
        args.model = None
    try:
        return (getattr(args, "fn", None) or cmd_all)(args)
    except KeyboardInterrupt:
        ui.say()
        return 130

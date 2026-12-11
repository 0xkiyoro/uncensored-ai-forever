"""Decide what to run now and what to keep, from the machine and the free disk."""
from . import catalog

KITS = ("pocket", "desk", "vault", "everything")
KIT_BLURB = {
    "pocket": "an uncensored chat model for this machine, Ollama, speech in and out, search",
    "desk": "pocket + the original to compare, image generation, a small model for a laptop",
    "vault": "desk + a bigger model for your next card, uncensored images, video, music",
    "everything": "the whole catalog",
}


def run_now(items, mach):
    """The best uncensored chat model this machine runs fully in fast memory.

    Falls back to the smallest one, which then runs slowly on the processor.
    """
    chats = [i for i in items if i["kind"] == "chat" and i.get("uncensored") and catalog.one_file(i)]
    if not chats:
        return None
    fits = [i for i in chats if catalog.need(i) <= mach["model_memory"]]
    if fits:
        return max(fits, key=lambda i: (i["tier"], i["size"]))
    return min(chats, key=lambda i: i["size"])


def ordered(items, mach):
    """Every catalog item as (kit, item), in the order the vault fills up."""
    by_id = {i["id"]: i for i in items}
    out, seen = [], set()

    def add(kit, item):
        if item and item["id"] not in seen and catalog.files_for(item, mach["os"]):
            seen.add(item["id"])
            out.append((kit, item))

    first = run_now(items, mach)
    add("pocket", first)
    for i in items:
        if i["kind"] in ("run", "hear", "speak", "find"):
            add("pocket", i)
    if first:
        add("desk", next((i for i in items if i.get("twin_of") == first["id"]), None))
    add("desk", by_id.get("draw-flux2-klein"))
    add("desk", by_id.get("chat-4b-free"))
    if first:
        bigger = [i for i in items if i["kind"] == "chat" and i.get("uncensored") and i["params_b"] > first["params_b"]]
        add("vault", min(bigger, key=lambda i: i["tier"]) if bigger else None)
    for i in items:
        if i["kind"] in ("draw", "film", "music"):
            add("vault", i)
    for i in items:
        add("everything", i)
    return out


def kit_items(order, kit):
    """The items of a kit: its own plus every smaller kit's."""
    upto = KITS.index(kit)
    return [item for k, item in order if KITS.index(k) <= upto]


def total(its, os_key):
    return sum(catalog.item_size(i, os_key) for i in its)


def reserve(free):
    """Disk space the plan leaves untouched: 10 GB or 5% of what is free, whichever is larger."""
    return max(10 * 2 ** 30, int(free * 0.05))


def best_kit(order, mach, free):
    """The largest kit that fits in the free space after the reserve, or None."""
    room = free - reserve(free)
    for kit in reversed(KITS):
        if total(kit_items(order, kit), mach["os"]) <= room:
            return kit
    return None


def trim(its, os_key, budget):
    """Keep items in order while they fit the budget in bytes. Returns (kept, dropped)."""
    kept, dropped, used = [], [], 0
    for i in its:
        s = catalog.item_size(i, os_key)
        if used + s <= budget:
            kept.append(i)
            used += s
        else:
            dropped.append(i)
    return kept, dropped

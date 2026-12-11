"""Load data/catalog.json and answer simple questions about its items."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "catalog.json"

# Room a chat model needs on top of its file: the conversation and the runtime's own buffers.
OVERHEAD = int(1.5 * 2 ** 30)

KINDS = {"chat": "chat", "code": "code", "draw": "images", "film": "video", "music": "music",
         "hear": "speech to text", "speak": "text to speech", "find": "search", "run": "runtime"}


def load(path=None):
    cat = json.loads(Path(path or CATALOG).read_text(encoding="utf-8"))
    if cat.get("schema") != 1:
        raise ValueError("catalog schema %r is not supported by this version" % cat.get("schema"))
    return cat


def files_for(item, os_key):
    """The files to fetch for this item on this system, each with an absolute URL."""
    if item["source"] == "github":
        f = item["files_by_os"].get(os_key)
        return [dict(f)] if f else []
    base = "https://huggingface.co/%s/resolve/%s/" % (item["repo"], item["revision"])
    return [dict(f, url=base + f["path"]) for f in item["files"]]


def item_size(item, os_key):
    return sum(f["size"] for f in files_for(item, os_key))


def need(item):
    """Memory a chat model needs to run fully in fast memory."""
    return item["size"] + OVERHEAD


def one_file(item):
    """True when Ollama can load it: a single .gguf file."""
    return item["source"] == "huggingface" and len(item["files"]) == 1 and item["files"][0]["path"].endswith(".gguf")

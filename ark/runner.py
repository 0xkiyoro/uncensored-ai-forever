"""Hand a saved chat model to Ollama, from the file on disk. No download happens here."""
import os
import shutil
import subprocess

NAME = "my-ai"


def find_ollama():
    exe = shutil.which("ollama")
    if exe:
        return exe
    for p in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
              "/Applications/Ollama.app/Contents/Resources/ollama", "/usr/local/bin/ollama"):
        if p and os.path.exists(p):
            return p
    return None


def context_for(model_size, model_memory):
    """Conversation length in tokens, sized to the memory left after the model loads."""
    spare = model_memory - model_size
    if spare >= 6 * 2 ** 30:
        return 32768
    if spare >= 3 * 2 ** 30:
        return 16384
    return 8192


def modelfile(gguf_path, ctx):
    return "FROM %s\nPARAMETER num_ctx %d\n" % (gguf_path.replace("\\", "/"), ctx)


def create(ollama, gguf_path, ctx, workdir, name=NAME):
    """Register the file with Ollama under a fixed name. Returns (ok, output)."""
    os.makedirs(workdir, exist_ok=True)
    mf = os.path.join(workdir, name + ".Modelfile")
    with open(mf, "w", encoding="utf-8") as f:
        f.write(modelfile(gguf_path, ctx))
    try:
        r = subprocess.run([ollama, "create", name, "-f", mf], capture_output=True, text=True, timeout=1800)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout + r.stderr).strip()

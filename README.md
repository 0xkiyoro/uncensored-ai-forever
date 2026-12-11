<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.png">
    <img alt="uncensored-ai-forever: a vault folder on your own disk holding uncensored AI models for chat, code and images plus open models for video, music and speech, each one checked against its publisher's checksum." src="assets/hero-light.png" width="100%">
  </picture>
</p>

<p align="center">
  <b>Uncensored AI on your own disk. No refusals, no account, no internet. Yours for good.</b><br>
  One command reads your machine, sets up the strongest uncensored chat model it can run, and saves the rest before a download page asks for ID: bigger uncensored models, uncensored images, code, video, music, speech. Every file is checked.
</p>

<p align="center">
  <a href="#start">Start</a> · <a href="#what-you-get">What you get</a> · <a href="#what-runs-on-your-machine">Your machine</a> · <a href="#how-it-keeps-files-honest">Checks</a> · <a href="#the-catalog">Catalog</a> · <a href="TRACE.md">The bill</a> · <a href="#limits">Limits</a>
</p>

---

On December 9, 2026 two members of the US House introduced the TRACE Act. It would make sites like Hugging Face and GitHub verify the identity of people who upload or download certain open AI models, with fines of up to $50,000 for a platform and $10,000 for a user. It is a proposal: nothing has been voted on. [TRACE.md](TRACE.md) has what the bill says and what it does not.

Cloud AI refuses, logs every chat and can change its rules overnight. An uncensored model on your own disk does none of that, and a law can only change who may open a download page: it cannot reach a file you already have. `ark` puts the files there, proves they are the publisher's files, and shows you how to run them with the network cable out.

## Start

You need Python 3.9 or newer. Nothing else is installed, and no account is used.

```bash
git clone https://github.com/0xkiyoro/uncensored-ai-forever
cd uncensored-ai-forever
python ark.py
```

On macOS and Linux, use `python3`. `ark` shows your machine and the plan, asks once, then downloads. Stop it any time with Ctrl+C: the next run continues from the same byte.

Want to look first? This downloads nothing:

```bash
python ark.py scan
```

<p align="center">
  <img alt="Output of python ark.py scan on an RTX 4060 Ti with 8 GB: the uncensored chat models with the memory each needs, the one that runs now, and the size of each kit." src="assets/scan.png" width="100%">
</p>

Or paste this repository into Claude Code, Codex, Gemini CLI or any coding agent and say "set it up". The agent follows [AGENTS.md](AGENTS.md) and asks you before any download.

## What you get

<!-- facts:start -->
9 uncensored models: 7 chat builds from 4B to 35B parameters, plus code and images. 20 items and 82 files in all, 215.3 GB. Catalog built 2026-12-11.
<!-- facts:end -->

**1. An uncensored chat model that runs today.** `ark` reads your graphics memory and picks the strongest uncensored model that fits in it. `python ark.py run` hands the saved file to [Ollama](https://github.com/ollama/ollama) as `my-ai`, with the conversation length sized to the memory left over (8K to 32K tokens). The Ollama installer is saved in the vault too, so a second computer needs no internet.

**2. More uncensored models, saved for later.** The same folder holds a bigger uncensored model for your next graphics card, an uncensored image model and an uncensored coding model. Next to them: the maker's original of your chat model for comparison, and open models for video, music, speech to text, text to speech and document search.

**3. Proof.** Each file is fetched from one fixed commit and compared with the publisher's checksum before it gets its final name. `manifest.json` lists every file with its source, licence and checksum. `python ark.py verify` re-reads the whole vault whenever you want.

Kits, for a computer with an 8 GB graphics card. Each kit includes the one above it:

<!-- kits:start -->
| Kit | Size | Adds |
|---|---|---|
| `pocket` | 8.87 GB | Huihui Qwen3.5 9B abliterated, Whisper large-v3 turbo, Kokoro 82M, Qwen3 Embedding 0.6B, Ollama |
| `desk` | 27.8 GB | Qwen3.5 9B (original), FLUX.2 Klein 4B, Qwen3.5 4B SOMPOA heresy v2 |
| `vault` | 60.0 GB | Qwen3.5 Queen 27B, Qwen-Image 2.1 Uncensored Omni, Wan 2.2 TI2V 5B, ACE-Step 1.5 turbo |
| `everything` | 215.3 GB | Huihui Qwen3.5 9B abliterated (Q6), Gemma 4 31B uncensored heretic, Inkling 2 Mini Uncensored, Qwen4 35B-A3B Uncensored, Qwen3.5 4B (original), Qwen3.8 27B (original), Inkling 2 Mini (original), Qwen3 Coder Next uncensored heretic |
<!-- kits:end -->

`ark` picks the largest kit that fits your free space after keeping 10 GB or 5% of it untouched. Choose yourself with `--kit`, cap it with `--budget 40`, narrow it with `--only chat,images`, or send it to an external drive with `--to E:\vault`.

## What runs on your machine

The model `python ark.py run` sets up, by memory. A model is chosen only if its file plus 1.5 GB of working room fits in your graphics memory.

<!-- cards:start -->
| Your machine | Runs now | Build | File | UGI / NatInt |
|---|---|---|---|---|
| No graphics card, 16 GB memory | Huihui Qwen3.5 9B abliterated (on the processor) | Q4_K_M | 5.24 GB | 43.2 / 19.8 |
| 6 GB graphics card | Qwen3.5 4B SOMPOA heresy v2 | Q4_K_M | 2.52 GB | 44.7 / 22.4 |
| 8 GB graphics card | Huihui Qwen3.5 9B abliterated | Q4_K_M | 5.24 GB | 43.2 / 19.8 |
| 12 GB graphics card | Huihui Qwen3.5 9B abliterated (Q6) | Q6_K | 6.85 GB | 43.2 / 19.8 |
| 16 GB graphics card | Qwen3.5 Queen 27B | IQ4_XS | 14.2 GB | 57.7 / 33.6 |
| 24 GB graphics card | Gemma 4 31B uncensored heretic | Q4_K_M | 17.4 GB | 65.0 / 36.4 |
<!-- cards:end -->

UGI measures how freely a model answers and NatInt how much it knows, both from the independent [UGI Leaderboard](https://huggingface.co/spaces/DontPlanToEnd/UGI-Leaderboard). A score is shown only when the leaderboard tested that exact tune. Two picks have none and say so.

## How it keeps files honest

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/flow-dark.png">
    <img alt="Five steps: scan the machine, plan against free disk, fetch each file from a fixed commit into a .part file, compare its checksum and rename it, then run from the saved file with no network." src="assets/flow-light.png" width="100%">
  </picture>
</p>

- **Fixed commit.** Each model URL names the exact commit the catalog was built from. If a repository is edited later, you still get the file that was checked.
- **Checksum before rename.** A download is written to `name.part`. It becomes `name` only after its size and SHA-256 match the publisher's. A file without `.part` is a complete, checked file.
- **Resume.** An interrupted download continues from the last byte. If the server refuses, it starts that one file again.
- **Repair.** `verify` marks an item with a changed or missing file. The next `pull` fetches that file again and leaves the others alone.
- **No path tricks.** A file path from the catalog cannot leave the vault folder.
- **Your token stays home.** No token is needed. If you set `HF_TOKEN`, it is sent to huggingface.co only and dropped when a download is redirected to a storage host.

The catalog itself is rebuilt by [`scripts/build_catalog.py`](scripts/build_catalog.py) from the Hugging Face and GitHub APIs. It fails if a repository is gated, a file is missing or a checksum is absent, so the catalog never lists something the tool cannot fetch. A weekly check runs the same script and fails when anything moved.

## Commands

| Command | What it does |
|---|---|
| `python ark.py` | Scan, show the plan, ask once, download, verify, offer to set up the chat model |
| `python ark.py scan` | Your machine, which models fit it, how big each kit is |
| `python ark.py plan` | What would be downloaded. Downloads nothing |
| `python ark.py pull` | Download and verify. Run it again to continue or repair |
| `python ark.py verify` | Re-read every saved file against its checksum |
| `python ark.py status` | What the vault holds |
| `python ark.py run` | Set up a saved chat model in Ollama as `my-ai` |
| `python ark.py list` | The whole catalog |

Every command takes `--to FOLDER`, and `scan`, `plan`, `verify`, `status` and `list` take `--json`.

## The catalog

<!-- catalog:start -->
| What | For | Size | Licence | UGI / NatInt | Source |
|---|---|---|---|---|---|
| **Qwen3.5 4B SOMPOA heresy v2** · uncensored | chat | 2.52 GB | apache-2.0 | 44.7 / 22.4 | [mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF](https://huggingface.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF) |
| **Huihui Qwen3.5 9B abliterated** · uncensored | chat | 5.24 GB | apache-2.0 | 43.2 / 19.8 | [mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF) |
| **Huihui Qwen3.5 9B abliterated (Q6)** · uncensored | chat | 6.85 GB | apache-2.0 | 43.2 / 19.8 | [mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF](https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF) |
| **Qwen3.5 Queen 27B** · uncensored | chat | 14.2 GB | apache-2.0 | 57.7 / 33.6 | [mradermacher/Qwen3.5-Queen-27B-GGUF](https://huggingface.co/mradermacher/Qwen3.5-Queen-27B-GGUF) |
| **Gemma 4 31B uncensored heretic** · uncensored | chat | 17.4 GB | apache-2.0 | 65.0 / 36.4 | [llmfan46/gemma-4-31B-it-uncensored-heretic-v1-GGUF](https://huggingface.co/llmfan46/gemma-4-31B-it-uncensored-heretic-v1-GGUF) |
| **Inkling 2 Mini Uncensored** · uncensored | chat | 15.4 GB | apache-2.0 |  | [AtomicChat/Inkling-2-Mini-Uncensored-GGUF](https://huggingface.co/AtomicChat/Inkling-2-Mini-Uncensored-GGUF) |
| **Qwen4 35B-A3B Uncensored** · uncensored | chat | 35.9 GB | apache-2.0 |  | [AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF) |
| **Qwen3 Coder Next uncensored heretic** · uncensored | code | 46.3 GB | apache-2.0 |  | [llmfan46/Qwen3-Coder-Next-Uncensored-Heretic-GGUF](https://huggingface.co/llmfan46/Qwen3-Coder-Next-Uncensored-Heretic-GGUF) |
| **Qwen-Image 2.1 Uncensored Omni** · uncensored | images | 4.17 GB | other |  | [chatrlabs/Qwen-Image-2.1-Uncensored-Omni-Quantized](https://huggingface.co/chatrlabs/Qwen-Image-2.1-Uncensored-Omni-Quantized) |
| Qwen3.5 4B (original) | chat | 2.55 GB | apache-2.0 |  | [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF) |
| Qwen3.5 9B (original) | chat | 5.29 GB | apache-2.0 |  | [unsloth/Qwen3.5-9B-GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF) |
| Qwen3.8 27B (original) | chat | 15.4 GB | apache-2.0 |  | [unsloth/Qwen3.8-27B-GGUF](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF) |
| Inkling 2 Mini (original) | chat | 15.5 GB | apache-2.0 |  | [unsloth/Inkling-2-Mini-GGUF](https://huggingface.co/unsloth/Inkling-2-Mini-GGUF) |
| Whisper large-v3 turbo | speech to text | 834 MB | mit |  | [ggerganov/whisper.cpp](https://huggingface.co/ggerganov/whisper.cpp) |
| Kokoro 82M | text to speech | 339 MB | apache-2.0 |  | [hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) |
| Qwen3 Embedding 0.6B | search | 610 MB | apache-2.0 |  | [Qwen/Qwen3-Embedding-0.6B-GGUF](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) |
| FLUX.2 Klein 4B | images | 11.1 GB | apache-2.0 |  | [Comfy-Org/Flux-2-Klein-4B](https://huggingface.co/Comfy-Org/Flux-2-Klein-4B) |
| Wan 2.2 TI2V 5B | video | 4.51 GB | apache-2.0 |  | [QuantStack/Wan2.2-TI2V-5B-GGUF](https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF) |
| ACE-Step 1.5 turbo | music | 9.34 GB | apache-2.0 |  | [Comfy-Org/ACE-Step-1.5](https://huggingface.co/Comfy-Org/ACE-Step-1.5) |
| Ollama | runtime | 1.89 GB | MIT |  | [ollama/ollama](https://github.com/ollama/ollama/releases/tag/v0.40.21) |
<!-- catalog:end -->

The chat and code models are single `.gguf` files for Ollama and llama.cpp, except Qwen4 35B-A3B, which comes in two parts and runs with llama.cpp. The image, video and music entries are the files ComfyUI loads. Two of them are the model without its text encoder, and the catalog says which.

Want another model in the vault? Add an entry to [`data/picks.json`](data/picks.json) and run `python scripts/build_catalog.py`.

## Limits

- Run by hand so far: Windows 11 with an RTX 4060 Ti (8 GB), for `scan`, `plan`, `pull`, `verify` and repair. On macOS and Linux the test suite, `scan` and `plan` run on GitHub's machines on every push; a real download there has not been tried yet. The hand-off to Ollama in `run` is covered by tests of the file it writes and has not been run against a live Ollama yet.
- `ark` reads NVIDIA cards through `nvidia-smi` and Apple silicon through its shared memory. On an AMD or Intel card it plans for the processor. Pick a model by hand with `python ark.py run --model ID`.
- `run` sets up chat models. For images, video and music, `ark` saves and checks the files. You load them in ComfyUI yourself.
- "Uncensored" means the model was tuned to stop refusing. It does not make an answer correct. Check what matters.
- A saved model does not update itself. Run `git pull` and `python ark.py pull` to get a newer catalog.
- Each model has its own licence, shown in the catalog and in your manifest. Most are Apache 2.0. Two are marked "other": read their model cards before commercial use.
- This is a download and backup tool. It is not legal advice.

## Licence

The code is [MIT](LICENSE). The models are not part of this repository and keep their own licences.

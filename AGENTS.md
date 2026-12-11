# For coding agents

The person asked you to set up this repository. Do these steps in order. Ask before every download.

1. Check Python: `python --version` (or `python3`). It must be 3.9 or newer. If it is missing, tell the person how to install it and stop.
2. Read the machine. This downloads nothing:
   `python ark.py scan --json`
   Tell the person in one or two sentences: their graphics memory, the model that runs now (`run_now`), and the kit that fits their disk (`best_kit`) with its size in GB (the `kits` values are bytes).
3. Show the plan. This downloads nothing:
   `python ark.py plan --json`
   Add `--kit pocket|desk|vault|everything`, `--budget GB`, `--only chat,images` or `--to FOLDER` if the person asked for less, more, or another drive.
4. Ask: "Download N GB to FOLDER?" Only after a yes:
   `python ark.py pull --yes` with the same options as step 3.
   It can run for hours. If it stops, run the same command again: it continues.
5. Check the result: `python ark.py verify --json`. `bad` must be an empty list. If it is not, run step 4 again.
6. Set up the chat model: `python ark.py run`.
   If it says Ollama is not installed, give the person the installer path it prints and wait. Do not run an installer yourself.
7. Tell the person the one command to chat: `ollama run my-ai`.

Rules:

- Never pass `--yes` before the person agreed to the size and the folder.
- Never set, print or ask for `HF_TOKEN`. No token is needed.
- Do not edit `data/catalog.json` by hand. To add a model, edit `data/picks.json` and run `python scripts/build_catalog.py`, then `python scripts/build_readme.py`.
- Exit codes: 0 done, 1 a download or check failed (run again), 2 nothing to act on or not enough space, 130 stopped by the person.

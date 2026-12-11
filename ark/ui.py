"""Terminal output: colours, sizes, tables, questions. No dependencies."""
import os
import sys

GB = 2 ** 30  # sizes are binary, the way Windows, nvidia-smi and graphics cards count them


def _colour_ok():
    if os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        return False
    if os.name == "nt":
        os.system("")  # turns on ANSI escape handling in the Windows console
    return True


_ON = _colour_ok()


def paint(text, code):
    return "\033[%sm%s\033[0m" % (code, text) if _ON else str(text)


def bold(t):
    return paint(t, "1")


def dim(t):
    return paint(t, "2")


def green(t):
    return paint(t, "32")


def yellow(t):
    return paint(t, "33")


def red(t):
    return paint(t, "31")


def size(n):
    """Bytes as a short human size: 812 MB, 5.24 GB, 1.2 TB."""
    n = float(n)
    if n >= 2 ** 40:
        return "%.1f TB" % (n / 2 ** 40)
    if n >= GB:
        return "%.2f GB" % (n / GB) if n < 10 * GB else "%.1f GB" % (n / GB)
    if n >= 2 ** 20:
        return "%.0f MB" % (n / 2 ** 20)
    return "%.0f KB" % (n / 1024)


def say(text=""):
    print(text)


def err(text):
    print(red("error: ") + str(text), file=sys.stderr)


def table(rows, head=None):
    """Print rows as aligned columns. Cells may carry colour codes: width uses the plain text."""
    import re
    plain = lambda c: re.sub(r"\033\[[0-9;]*m", "", str(c))
    allrows = ([head] if head else []) + rows
    if not allrows:
        return
    widths = [max(len(plain(r[i])) for r in allrows) for i in range(len(allrows[0]))]
    for n, r in enumerate(allrows):
        line = "  ".join(str(c) + " " * (widths[i] - len(plain(c))) for i, c in enumerate(r))
        print(bold(line) if head and n == 0 else line)


def ask(question, default=True, assume_yes=False):
    """Yes/no question. With no terminal attached it returns the default instead of hanging."""
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        return default
    hint = " [Y/n] " if default else " [y/N] "
    try:
        answer = input(question + hint).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return default if not answer else answer in ("y", "yes")

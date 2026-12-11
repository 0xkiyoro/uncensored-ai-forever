"""Download one file with resume and checksum. Standard library only.

A download goes to <name>.part and is renamed only after its size and checksum match,
so a file without the .part ending is always a complete, verified file.
"""
import hashlib
import http.client
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

CHUNK = 1024 * 1024
UA = "uncensored-ai-forever/0.1"


class ChecksumError(Exception):
    pass


class _DropAuthOnOtherHost(urllib.request.HTTPRedirectHandler):
    """Hugging Face redirects to a storage host. The token must not follow it there."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urlparse(newurl).hostname != urlparse(req.full_url).hostname:
            for store in (new.headers, new.unredirected_hdrs):
                for key in [k for k in store if k.lower() == "authorization"]:
                    del store[key]
        return new


_OPENER = urllib.request.build_opener(_DropAuthOnOtherHost)


def _hashers(size, sha256, git_sha1):
    hs = {}
    if sha256:
        hs["sha256"] = (hashlib.sha256(), sha256)
    if git_sha1:
        h = hashlib.sha1()
        h.update(b"blob %d\0" % size)  # git hashes a header before the content
        hs["git_sha1"] = (h, git_sha1)
    return hs


def hash_file(path, size, sha256=None, git_sha1=None, on_bytes=None):
    """True when the file at path has the expected size and checksum."""
    if os.path.getsize(path) != size:
        return False
    hs = _hashers(size, sha256, git_sha1)
    with open(path, "rb") as f:
        while True:
            block = f.read(CHUNK)
            if not block:
                break
            for h, _ in hs.values():
                h.update(block)
            if on_bytes:
                on_bytes(len(block))
    return all(h.hexdigest() == want for h, want in hs.values())


def _token_for(url, token):
    host = urlparse(url).hostname or ""
    return token if token and (host == "huggingface.co" or host.endswith(".huggingface.co")) else None


def download(url, dest, size, sha256=None, git_sha1=None, token=None, progress=None, retries=5, opener=None):
    """Fetch url to dest. Resumes a .part file, verifies, then renames. Returns bytes fetched this call.

    progress(done, total) is called as bytes arrive. Raises ChecksumError when the finished
    file does not match, after deleting it so the next run starts clean.
    """
    opener = opener or _OPENER
    part = dest + ".part"
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    if os.path.exists(part) and os.path.getsize(part) > size:
        os.remove(part)
    fetched, attempt = 0, 0
    while True:
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= size:
            break
        headers = {"User-Agent": UA}
        if have:
            headers["Range"] = "bytes=%d-" % have
        tok = _token_for(url, token)
        if tok:
            headers["Authorization"] = "Bearer " + tok
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=60) as r:
                if have and r.status != 206:
                    have = 0  # the server ignored the range: start the file again
                with open(part, "ab" if have else "wb") as f:
                    while True:
                        block = r.read(CHUNK)
                        if not block:
                            break
                        f.write(block)
                        have += len(block)
                        fetched += len(block)
                        if progress:
                            progress(have, size)
            attempt = 0
            if have < size:
                raise http.client.IncompleteRead(b"", size - have)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404):
                raise
            attempt += 1
            if attempt > retries:
                raise
            time.sleep(min(30, 2 ** attempt))
        except (urllib.error.URLError, http.client.HTTPException, OSError):
            attempt += 1
            if attempt > retries:
                raise
            time.sleep(min(30, 2 ** attempt))
    if not hash_file(part, size, sha256, git_sha1):
        os.remove(part)
        raise ChecksumError("%s does not match its checksum and was deleted. Run again to fetch it fresh." % os.path.basename(dest))
    os.replace(part, dest)
    return fetched

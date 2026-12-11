"""SEC EDGAR client. The requester identification comes only from SEC_USER_AGENT.

The value is sent to *.sec.gov over HTTPS and nowhere else: redirects that leave
sec.gov are refused, and it is never written to files, manifests, logs or
exception messages. HTTP 401/403 stops immediately.
"""
import datetime as dt
import gzip
import hashlib
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from ingestion.disk import ensure_disk

MIN_INTERVAL = 0.2  # at most 5 requests per second
MAX_ATTEMPTS = 3
MAX_RETRY_AFTER = 120
_last = [0.0]

class SecBlocked(RuntimeError):
    def __init__(self, status, url):
        self.status = status
        self.url = url
        self.at = dt.datetime.now(dt.timezone.utc).isoformat()
        super().__init__(f"SEC refused access: HTTP {status} at {self.at} for {url}. Stop; do not retry.")

def user_agent(environ=None):
    value = (os.environ if environ is None else environ).get("SEC_USER_AGENT") or ""
    if " " not in value or "@" not in value or "\n" in value or "\r" in value:
        raise ValueError("Set SEC_USER_AGENT to a research name and contact (the value is not shown)")
    return value

def is_sec(url):
    parts = urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (host == "sec.gov" or host.endswith(".sec.gov"))

class _SecOnlyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_sec(newurl):
            raise ValueError("Refusing a redirect that leaves sec.gov")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def _open(request):
    return urllib.request.build_opener(_SecOnlyRedirects).open(request, timeout=120)

def _wait():
    delay = _last[0] + MIN_INTERVAL - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    _last[0] = time.monotonic()

def _stream(url, agent, tmp, opener):
    raw = hashlib.sha256()
    size = 0
    request = urllib.request.Request(url, headers={"User-Agent": agent})
    with opener(request) as response, tmp.open("xb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            ensure_disk(tmp, len(block))
            gz.write(block)
            raw.update(block)
            size += len(block)
        expected = response.headers.get("Content-Length")
        if expected and size != int(expected):
            raise IOError("Truncated response")
    if not size:
        raise IOError("Empty response")
    return raw.hexdigest(), size

def fetch(root, job, agent, opener=_open, sleep=time.sleep):
    """Stream one SEC document into <root>/<name> (gzip). Returns its manifest entry."""
    source, url, name = job
    if not is_sec(url):
        raise ValueError("The SEC client only talks to sec.gov over HTTPS")
    if not name.endswith(".gz"):
        raise ValueError("SEC documents are stored gzip-compressed")
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    if path.exists():
        raise ValueError("Unmanifested staged file: " + name)
    ensure_disk(path)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if tmp.exists():
            tmp.unlink()
        _wait()
        try:
            content_sha, content_bytes = _stream(url, agent, tmp, opener)
            break
        except urllib.error.HTTPError as ex:
            if tmp.exists():
                tmp.unlink()
            if ex.code in (401, 403):
                raise SecBlocked(ex.code, url) from None
            if ex.code not in (429, 500, 502, 503, 504) or attempt == MAX_ATTEMPTS:
                raise
            retry = ex.headers.get("Retry-After", "") if ex.headers else ""
            if retry and (not retry.isdigit() or int(retry) > MAX_RETRY_AFTER):
                raise
            sleep(max(2**attempt, int(retry) if retry else 0))
        except (urllib.error.URLError, TimeoutError):
            if tmp.exists():
                tmp.unlink()
            if attempt == MAX_ATTEMPTS:
                raise
            sleep(2**attempt)
        except BaseException:
            if tmp.exists():
                tmp.unlink()
            raise
    tmp.rename(path)
    stored = path.read_bytes()
    return dict(source_id=source, url=url, path=name, sha256=hashlib.sha256(stored).hexdigest(), bytes=len(stored),
                content_sha256=content_sha, content_bytes=content_bytes,
                retrieved_at=dt.datetime.now(dt.timezone.utc).isoformat(), redistribution="pending_review")

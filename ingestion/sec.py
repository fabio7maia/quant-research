"""SEC EDGAR client. The requester identification comes only from SEC_USER_AGENT.

The value is sent to *.sec.gov over HTTPS and nowhere else: redirects that leave
sec.gov are refused, and it is never written to files, manifests, logs or
exception messages. HTTP 401/403 stops immediately.
"""
import datetime as dt
import gzip
import hashlib
import http.client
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
    if " " not in value or "@" not in value or "\n" in value or "\r" in value or not value.isascii():
        raise ValueError("Set SEC_USER_AGENT to a research name and contact, ASCII only (the value is not shown)")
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

def _stream(url, agent, tmp, opener, compress):
    raw = hashlib.sha256()
    size = 0
    request = urllib.request.Request(url, headers={"User-Agent": agent})
    with opener(request) as response, tmp.open("xb") as f:
        out = gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) if compress else f
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            ensure_disk(tmp, len(block))
            out.write(block)
            raw.update(block)
            size += len(block)
        if compress:
            out.close()
        expected = response.headers.get("Content-Length")
        if expected and size != int(expected):
            raise IOError("Truncated response")
    if not size:
        raise IOError("Empty response")
    return raw.hexdigest(), size

def request(url, agent, tmp, opener=_open, sleep=time.sleep, compress=True):
    """Write one sec.gov response to tmp. Returns (sha256, bytes) of the response content.

    Rate limited. 401/403 stops with SecBlocked; 429, 5xx and network errors are retried;
    anything else (404 included) is raised. tmp is removed on every failure.
    """
    if not is_sec(url):
        raise ValueError("The SEC client only talks to sec.gov over HTTPS")
    tmp = Path(tmp)
    tmp.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if tmp.exists():
            tmp.unlink()
        _wait()
        try:
            return _stream(url, agent, tmp, opener, compress)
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
        except (OSError, http.client.HTTPException):
            if tmp.exists():
                tmp.unlink()
            if attempt == MAX_ATTEMPTS:
                raise
            sleep(2**attempt)
        except BaseException:
            if tmp.exists():
                tmp.unlink()
            raise

def entry(source, url, name, path, content_sha, content_bytes):
    stored = Path(path).read_bytes()
    return dict(source_id=source, url=url, path=name, sha256=hashlib.sha256(stored).hexdigest(), bytes=len(stored),
                content_sha256=content_sha, content_bytes=content_bytes,
                retrieved_at=dt.datetime.now(dt.timezone.utc).isoformat(), redistribution="pending_review")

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
    content_sha, content_bytes = request(url, agent, tmp, opener, sleep)
    tmp.rename(path)
    return entry(source, url, name, path, content_sha, content_bytes)

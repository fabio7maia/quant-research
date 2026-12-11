"""SEC Financial Statement Data Sets: keep only sub.txt of each quarterly zip.

sub.txt has one row per XBRL filing with the registrant SIC code and acceptance time as of
that filing. Each zip is downloaded, its sub.txt stored gzip-compressed (all rows, so the
raw snapshot does not depend on the universe) with the zip checksum, and the zip deleted.
"""
import csv
import datetime as dt
import gzip
import hashlib
import io
import re
import time
import zipfile
from pathlib import Path

from ingestion import sec
from ingestion.disk import ensure_disk

URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{quarter}.zip"
FIRST = (2009, 1)
# Quarter fetched first: it proves the URL pattern and the columns before ~70 downloads.
PROBE = "2024q4"
REQUIRED = ("adsh", "cik", "name", "sic", "form", "filed", "accepted", "period", "instance")


def quarters(end):
    """Every quarter label from 2009q1 to the quarter containing END."""
    end = dt.date.fromisoformat(end) if isinstance(end, str) else end
    year, quarter = FIRST
    out = []
    while (year, quarter) <= (end.year, (end.month - 1) // 3 + 1):
        out.append(f"{year}q{quarter}")
        year, quarter = (year, quarter + 1) if quarter < 4 else (year + 1, 1)
    return out


def job(quarter):
    if not re.fullmatch(r"\d{4}q[1-4]", quarter):
        raise ValueError("Invalid quarter")
    return ("sec-fsds", URL.format(quarter=quarter), f"fsds/{quarter}-sub.txt.gz")


def header(line):
    names = line.rstrip("\r\n").split("\t")
    missing = [c for c in REQUIRED if c not in names]
    if missing:
        raise ValueError(f"Unexpected sub.txt columns; missing {missing}; header: {names[:40]}")
    return names


def fetch(root, job_, agent, opener=sec._open, sleep=time.sleep):
    source, url, name = job_
    path = Path(root) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise ValueError("Unmanifested staged file: " + name)
    archive = path.with_name(path.name + ".zip.partial")
    tmp = path.with_name(path.name + ".partial")
    ensure_disk(path)
    zip_sha, zip_bytes = sec.request(url, agent, archive, opener, sleep, compress=False)
    try:
        content = hashlib.sha256()
        size = 0
        with zipfile.ZipFile(archive) as z, z.open("sub.txt") as member:
            columns = header(member.readline().decode("utf-8", "replace"))
            ensure_disk(path, 8 * z.getinfo("sub.txt").file_size)
            member.seek(0)
            with tmp.open("wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz:
                while True:
                    block = member.read(1024 * 1024)
                    if not block:
                        break
                    gz.write(block)
                    content.update(block)
                    size += len(block)
        tmp.rename(path)
    finally:
        archive.unlink()
        if tmp.exists():
            tmp.unlink()
    result = sec.entry(source, url, name, path, content.hexdigest(), size)
    return dict(result, zip_sha256=zip_sha, zip_bytes=zip_bytes, header=columns)


def rows(path):
    """Rows of one stored sub.txt.gz (tab separated, no quoting)."""
    with gzip.open(path, "rb") as f:
        text = io.TextIOWrapper(f, encoding="utf-8", errors="replace", newline="")
        columns = header(text.readline())
        for line in csv.reader(text, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not line:
                continue
            if len(line) != len(columns):
                raise ValueError(f"Misaligned sub.txt row in {Path(path).name}")
            yield dict(zip(columns, line))

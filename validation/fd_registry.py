"""Append-only experiment registry and run checkpoints of the factor-discovery phase.

results/factor-discovery/registry.json holds one entry per experiment (negative and failed ones
included); data/runs/fd/<run_id>/run.json is the checkpoint of one execution. A configuration
that is `done` never runs again unless forced with a recorded reason.
"""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path

from ingestion.disk import ensure_disk

REGISTRY = Path("results/factor-discovery/registry.json")
RUNS = Path("runs/fd")  # under the data root
SCHEMA = "fd-registry-v1"
STATES = ("done", "failed", "skipped_budget")
FIELDS = ("kind", "family", "config", "protocol_sha", "run_id", "state", "result_file", "result_sha", "commit",
          "forced_reason")


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str,
                                     allow_nan=False).encode()).hexdigest()


def load(root="."):
    path = Path(root) / REGISTRY
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    if data.get("schema") != SCHEMA:
        raise ValueError("Unknown registry schema")
    return data["entries"]


def done(entries, config_sha):
    return next((e for e in entries if e["config_sha"] == config_sha and e["state"] == "done"), None)


def used(entries, kind):
    """Distinct configurations of a kind that were attempted; a failed attempt counts."""
    return {e["config_sha"] for e in entries if e["kind"] == kind and e["state"] in ("done", "failed")}


def append(root, entries, budgets=None):
    """Append entries and return them as written. Earlier entries are never changed.

    A new configuration beyond the budget of its kind is recorded as skipped_budget; the caller
    must not have run it.
    """
    existing = load(root)
    written = list(existing)
    for entry in entries:
        extra = set(entry) - set(FIELDS)
        if extra or entry.get("state") not in STATES or not entry.get("kind"):
            raise ValueError("Invalid registry entry")
        row = {k: entry.get(k) for k in FIELDS}
        row["config_sha"] = canonical_sha(row["config"])
        limit = (budgets or {}).get(row["kind"])
        if limit is not None and row["config_sha"] not in used(written, row["kind"]) \
                and len(used(written, row["kind"])) >= limit:
            row.update(state="skipped_budget", result_file=None, result_sha=None)
        row["id"] = "E%05d" % (len(written) + 1)
        row["recorded_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        written.append(row)
    path = Path(root) / REGISTRY
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_suffix(".tmp")
    stage.write_text(json.dumps(dict(schema=SCHEMA, entries=written), indent=1, default=str, allow_nan=False) + "\n")
    os.replace(stage, path)
    return written[len(existing):]


class Checkpoint:
    """data/runs/fd/<run_id>/run.json: commit, protocol, data and configuration hashes, seed, state."""

    def __init__(self, data_root, config, protocol_sha, commit, data_sha, seed, forced_reason=None):
        self.config_sha = canonical_sha(config)
        now = dt.datetime.now(dt.timezone.utc)
        self.run_id = now.strftime("%Y%m%dT%H%M%S%fZ") + "-" + self.config_sha[:8]
        self.path = Path(data_root) / RUNS / self.run_id / "run.json"
        ensure_disk(self.path, 1024**2)
        self.path.parent.mkdir(parents=True, exist_ok=False)
        self.record = dict(run_id=self.run_id, commit=commit, protocol_sha=protocol_sha, data_sha=data_sha,
                           config=config, config_sha=self.config_sha, seed=seed, forced_reason=forced_reason)
        self.write("running")

    def write(self, state, **extra):
        self.record.update(state=state, **extra)
        self.path.write_text(json.dumps(self.record, indent=2, default=str, allow_nan=False) + "\n")

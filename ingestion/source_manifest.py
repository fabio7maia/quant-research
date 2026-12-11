"""Write the committed description of a local snapshot: sources and checksums, no data.

Reads data/raw, data/normalized and data/validation for one snapshot and verifies them.
With --raw-only, for snapshots that are not normalised (names and SEC universe downloads),
only data/raw is read.
"""
import argparse
import json
from pathlib import Path
from ingestion.normalize import digest, verified

KEYS = ("source_id", "url", "path", "sha256", "bytes", "retrieved_at", "content_sha256", "content_bytes",
        "seed_snapshot", "zip_sha256", "zip_bytes", "header")
POLICY = "pending_review: local research use only, data is not in Git"

def describe_raw(snapshot, data_root=Path("data")):
    raw = Path(data_root) / "raw" / snapshot
    manifest, _ = verified(raw)
    result = dict(snapshot_id=snapshot, profile=manifest.get("profile"), end_exclusive=manifest.get("end_exclusive"),
                  created_at=manifest["created_at"], completed_at=manifest["completed_at"],
                  raw_manifest_sha256=digest(raw / "manifest.json"),
                  files=[{k: e[k] for k in KEYS if k in e} for e in manifest["files"]], redistribution=POLICY)
    for k in ("unavailable", "quarters"):
        if k in manifest:
            result[k] = manifest[k]
    return result

def describe(snapshot, data_root=Path("data")):
    data_root = Path(data_root)
    raw = data_root / "raw" / snapshot
    normalized = data_root / "normalized" / snapshot / "manifest.json"
    report = data_root / "validation" / (snapshot + ".json")
    manifest, _ = verified(raw)
    nm = json.loads(normalized.read_text())
    vr = json.loads(report.read_text())
    if nm["raw_manifest_sha256"] != digest(raw / "manifest.json") or vr["normalized_manifest_sha256"] != digest(normalized):
        raise ValueError("Mismatched snapshot manifests/reports")
    return dict(snapshot_id=snapshot, profile=manifest["profile"], end=vr["coverage"].get("end"),
                end_exclusive=manifest.get("end_exclusive"), created_at=manifest["created_at"],
                completed_at=manifest["completed_at"], raw_manifest_sha256=digest(raw / "manifest.json"),
                normalized_manifest_sha256=digest(normalized),
                validation=dict(status=vr["status"], sha256=digest(report), error_count=len(vr["errors"]),
                                warning_count=len(vr["warnings"]), errors=vr["errors"], warnings=vr["warnings"]),
                files=[{k: e[k] for k in KEYS if k in e} for e in manifest["files"]],
                normalized=nm["artifacts"], sec_tag_allowlist=nm.get("sec_tag_allowlist"),
                redistribution=POLICY)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--raw-only", action="store_true")
    a = p.parse_args()
    result = (describe_raw if a.raw_only else describe)(a.snapshot)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(result["snapshot_id"], result.get("end_exclusive"), len(result["files"]))

if __name__ == "__main__":
    main()

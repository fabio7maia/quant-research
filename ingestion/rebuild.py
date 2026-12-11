"""Run acquisition, normalization and validation for the common 34-stock cohort.
Requires explicit source-terms acknowledgement. Raw data stays local.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",required=True)
    p.add_argument("--end-exclusive",required=True,help="day after the last session wanted (YYYY-MM-DD)")
    p.add_argument("--accept-source-terms",action="store_true",required=True)
    a=p.parse_args()
    if not os.environ.get("SEC_USER_AGENT"):
        p.error("Set SEC_USER_AGENT to your real organization and contact")
    root=Path("data")
    raw=root/"raw"/a.snapshot
    out=root/"normalized"/a.snapshot
    report=root/"validation"/(a.snapshot+".json")
    if any(x.exists() for x in (raw,out,report)):
        p.error("Snapshot ID already exists; choose a fresh ID or run individual stages")
    subprocess.run([sys.executable,"-m","ingestion.download","--snapshot",a.snapshot,"--end-exclusive",a.end_exclusive,
        "--source","sec","--source","yahoo","--source","sp500","--source","french","--source","indices","--accept-source-terms"],check=True)
    subprocess.run([sys.executable,"-m","ingestion.normalize","--raw",str(raw),"--out",str(out),"--profile","core"],check=True)
    subprocess.run([sys.executable,"-m","ingestion.validate","--snapshot",str(out),"--report",str(report)],check=True)
if __name__=="__main__": main()

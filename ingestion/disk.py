"""Disk floor guard used by every fetch path."""
import shutil
from pathlib import Path

FLOOR = 5 * 1024**3
UNKNOWN_SIZE = 200 * 1024**2

class DiskFloor(RuntimeError):
    pass

def ensure_disk(path, expected_bytes=UNKNOWN_SIZE, floor=FLOOR):
    """Abort before writing if the file would leave less than the floor free."""
    p = Path(path).resolve()
    while not p.exists():
        p = p.parent
    free = shutil.disk_usage(p).free
    if free - expected_bytes < floor:
        raise DiskFloor(f"Not enough free disk: {free} bytes free, {expected_bytes} needed above a {floor} floor")

"""Adapters for the historical index and Fama-French files used in research."""
import csv
import datetime as dt
import re
import zipfile

def historical_rows(path):
    symbol={"DJA.csv":"^DJI","SP500.csv":"^GSPC"}[path.name]
    with path.open(newline="",encoding="utf-8-sig") as f:
        reader=csv.reader(f)
        header=next(reader)
        if header[0] not in ("","Date") or "Close" not in header:
            raise ValueError("Unexpected historical index CSV header")
        pos=header.index("Close")
        for r in reader:
            if not r: continue
            # Earlier files contain synthetic OHLC and zero volume. Only close is used.
            yield dict(symbol=symbol,session_date=dt.date.fromisoformat(r[0]).isoformat(),
                       close=float(r[pos]),source_file=path.name,price_basis="historical_price_index")

def zip_text(path):
    with zipfile.ZipFile(path) as z:
        names=[n for n in z.namelist() if not n.endswith("/")]
        if len(names)!=1:
            raise ValueError("Expected one academic source file in "+path.name)
        return z.read(names[0]).decode("latin1")

def sic_rows(path):
    taxonomy={"Siccodes5.zip":"FF5","Siccodes12.zip":"FF12"}[path.name]
    group=None
    for line in zip_text(path).splitlines():
        header=re.match(r"^\s*(\d{1,2})\s+([A-Za-z][A-Za-z0-9]*)\s+",line)
        if header: group=header.group(2)
        r=re.match(r"^\s*(\d{4})-(\d{4})",line)
        if r and group:
            yield dict(taxonomy=taxonomy,group_code=group,sic_start=int(r.group(1)),
                       sic_end=int(r.group(2)),source_file=path.name)

def academic_rows(path):
    """First monthly value-weighted block (or the monthly factor series).
    Original provider values are percentages, normalized here to decimal returns.
    """
    header=None
    started=False
    for line in zip_text(path).splitlines():
        r=next(csv.reader([line]))
        if not r:
            if started: break
            continue
        first=r[0].strip()
        if first=="" and len(r)>1 and not started:
            header=[x.strip() for x in r[1:]]
        elif re.fullmatch(r"\d{6}",first) and header:
            if len(r)!=len(header)+1:
                raise ValueError("Misaligned academic monthly row")
            month=dt.date(int(first[:4]),int(first[4:]),1).isoformat()
            started=True
            for name,val in zip(header,r[1:]):
                v=float(val)
                yield dict(dataset=path.stem,month=month,series=name,
                           return_decimal=None if v in (-99.99,-999.) else v/100,
                           source_file=path.name,weighting="factor" if path.name.startswith("F-F_") else "value_weighted")
        elif started:
            break
    if not started:
        raise ValueError("No monthly block in "+path.name)

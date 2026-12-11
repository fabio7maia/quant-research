"""Loopback HTTP JSON server for a trusted private single-tenant deployment."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
import threading
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from research_api.service import (Jobs,Registry,Problem,normalize_request,summary,compare,
                                  signals,read_json,integer,STOCK,CONTROLS,KINDS)

from research_api.details import curve, robustness, dataset_details

MAX_BODY=16384
def handler(root,jobs,registry,token,stock_research=False):
    stock_lock=threading.BoundedSemaphore(1)
    class Handler(BaseHTTPRequestHandler):
        server_version="QuantResearch/1"
        def setup(self):
            super().setup();self.connection.settimeout(10)
        def log_message(self,*args):pass # avoid accidental secret/query logging
        def reply(self,status,payload):
            b=json.dumps(payload,allow_nan=False,separators=(",",":")).encode()
            self.send_response(status);self.send_header("Content-Type","application/json")
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
        def body(self):
            if self.headers.get("Transfer-Encoding"):raise Problem(400,"unsupported_transfer_encoding")
            if self.headers.get_content_type()!="application/json":raise Problem(415,"json_required")
            try:n=int(self.headers.get("Content-Length",""))
            except ValueError:raise Problem(400,"invalid_length")
            if not 0<n<=MAX_BODY:raise Problem(413,"invalid_body_size")
            try:return json.loads(self.rfile.read(n),parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
            except (ValueError,UnicodeError):raise Problem(400,"invalid_json")
        def route(self,method):
            if not hmac.compare_digest(self.headers.get("Authorization","").encode(),("Bearer "+token).encode()):
                raise Problem(401,"unauthorized")
            parsed=urlsplit(self.path);parts=parsed.path.strip("/").split("/")
            query=parse_qs(parsed.query,keep_blank_values=True)
            if any(len(v)!=1 for v in query.values()):raise Problem(400,"invalid_query")
            if method=="GET" and parts==["v1","health"]:return 200,{"status":"ok","version":"1","scope":"research_only"}
            if method=="POST" and parts==["v1","stock-research","compare"]:
                if not stock_research:raise Problem(404,"stock_research_disabled")
                if query:raise Problem(400,"invalid_query")
                from research_api.stock_research import report, validate_request
                from research_api.strategy_summary import normalize_weights
                try:
                    body=self.body()
                    if not isinstance(body,dict):raise ValueError("Invalid request")
                    weights=normalize_weights(body.pop("strategy_weights",None))
                    tickers,history=validate_request(body)
                except ValueError:raise Problem(400,"invalid_stock_comparison")
                if not stock_lock.acquire(blocking=False):raise Problem(503,"stock_research_busy")
                try:
                    cache=root/"data"/"stock-research"/"v1"
                    if not (cache/"manifest.json").is_file():raise Problem(503,"stock_cache_unavailable")
                    return 200,report(cache,tickers,history,weights)
                finally:stock_lock.release()
            if method=="GET" and parts==["v1","strategies"]:
                catalog=read_json(root/"strategies"/"candidates.json")
                return 200,{"supported":list(STOCK+CONTROLS),"experiments":list(KINDS),
                            "definitions":catalog,"note":"Reported checkpoints are unreplicated, not API execution results."}
            if method=="GET" and parts==["v1","datasets"]:return 200,{"datasets":registry.catalog()}
            if method=="GET" and len(parts)==3 and parts[:2]==["v1","datasets"]:
                return 200,dataset_details(registry,parts[2])
            if parts==["v1","jobs"]:
                if method=="POST":
                    q=normalize_request(self.body());fp=registry.check(q)
                    j,new=jobs.submit(q,fp,self.headers.get("Idempotency-Key"))
                    return (202 if new else 200),j
                if method=="GET":
                    try:
                        limit=int(query.get("limit",["20"])[0]);offset=int(query.get("offset",["0"])[0])
                    except ValueError:raise Problem(400,"invalid_pagination")
                    if set(query)-{"limit","offset"} or not 1<=limit<=100 or not 0<=offset<=100000:raise Problem(400,"invalid_pagination")
                    return 200,{"jobs":jobs.list(limit,offset),"limit":limit,"offset":offset}
            if method=="POST" and parts==["v1","compare"]:
                b=self.body()
                if not isinstance(b,dict) or set(b)!={"job_ids"}:raise Problem(400,"invalid_comparison")
                return 200,compare(root,jobs,b["job_ids"])
            if len(parts)>=3 and parts[:2]==["v1","jobs"]:
                key=parts[2]
                if method=="GET" and len(parts)==3:return 200,jobs.get(key)
                if method=="POST" and parts[3:]==["cancel"]:return 200,jobs.cancel(key)
                if method=="GET" and parts[3:]==["result"]:return 200,summary(root,jobs.get(key))
                if method=="GET" and parts[3:]==["curve"]:
                    if set(query)!={"strategy"}:raise Problem(400,"strategy_required")
                    return 200,curve(root,jobs.get(key),query["strategy"][0])
                if method=="GET" and parts[3:]==["robustness"]:
                    if set(query)!={"strategy"}:raise Problem(400,"strategy_required")
                    return 200,robustness(root,jobs.get(key),query["strategy"][0])
                if method=="GET" and parts[3:]==["signals"]:
                    if set(query)!={"date"}:raise Problem(400,"date_required")
                    return 200,signals(root,jobs.get(key),query["date"][0])
            raise Problem(404,"unknown_endpoint")
        def dispatch(self,method):
            try:status,payload=self.route(method)
            except Problem as ex:status,payload=ex.status,{"error":ex.code}
            except Exception:status,payload=500,{"error":"internal_error"}
            self.reply(status,payload)
        def do_GET(self):self.dispatch("GET")
        def do_POST(self):self.dispatch("POST")
    return Handler

def create_server(root,registry_path,token,port=8765,host="127.0.0.1",stock_research=False):
    if host not in ("127.0.0.1","localhost"):raise ValueError("Loopback only; use a trusted authenticated TLS gateway")
    if len(token)<32:raise ValueError("Use a strong QUANT_API_TOKEN of at least 32 characters")
    root=Path(root).resolve()
    jobs=Jobs(root/"data"/"api"/"jobs.sqlite3")
    return ThreadingHTTPServer((host,port),handler(root,jobs,Registry(root,registry_path),token,stock_research))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.cwd())
    p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--enable-stock-research",action="store_true",help="Authorize private sharing of derived company reports from fixed local cache")
    a=p.parse_args()
    with create_server(a.root,a.registry,os.environ.get("QUANT_API_TOKEN",""),a.port,stock_research=a.enable_stock_research) as server:
        server.serve_forever()
if __name__=="__main__":main()

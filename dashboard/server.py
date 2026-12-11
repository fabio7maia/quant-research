"""Loopback-only dashboard and bounded same-origin proxy. No API token in JS."""
import argparse
import base64
import hmac
import http.client
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from research_api.stock_report import dashboard_assets

ASSETS={"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8")}
ID=r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}"
GET=re.compile(r"^/v1/(?:health|strategies|datasets(?:/"+ID+r")?|jobs(?:/"+ID+r"(?:/(?:result|signals|curve|robustness))?)?)$")
POST=re.compile(r"^/v1/(?:jobs(?:/"+ID+r"/cancel)?|compare|stock-research/compare)$")
MAX_RESPONSE=16*1024*1024
MAX_BODY=16384
def create_server(token,password,api_port=8765,port=8766):
    if min(len(token),len(password))<32 or token==password:
        raise ValueError("Use separate random API and dashboard credentials (>=32 chars)")
    if not 1<=api_port<=65535:raise ValueError("Invalid API port")
    assets=Path(__file__).parent/"static"
    stock_assets=dashboard_assets()
    expected=("Basic "+base64.b64encode(("research:"+password).encode()).decode()).encode()
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup();self.connection.settimeout(15)
        def log_message(self,*args):pass
        def respond(self,status,data,mime="application/json",challenge=False):
            self.send_response(status)
            if challenge:self.send_header("WWW-Authenticate",'Basic realm="Quant Research local", charset="UTF-8"')
            self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer");self.send_header("X-Frame-Options","DENY")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(data)
        def error(self,status,code,challenge=False):
            self.respond(status,json.dumps({"error":code}).encode(),challenge=challenge)
        def dispatch(self,method):
            host="127.0.0.1:"+str(self.server.server_port)
            if self.headers.get("Host")!=host:return self.error(403,"invalid_host")
            if not hmac.compare_digest(self.headers.get("Authorization","").encode(),expected):
                return self.error(401,"dashboard_auth_required",True)
            u=urlsplit(self.path)
            if u.scheme or u.netloc or u.fragment:return self.error(400,"invalid_target")
            if method=="GET" and u.path in stock_assets and not u.query:
                body,mime=stock_assets[u.path];return self.respond(200,body.encode("utf-8"),mime)
            if method=="GET" and u.path in ASSETS and not u.query:
                file,mime=ASSETS[u.path];return self.respond(200,(assets/file).read_bytes(),mime)
            route=GET if method=="GET" else POST
            if not route.fullmatch(u.path):return self.error(404,"unknown_endpoint")
            data=None;headers={"Authorization":"Bearer "+token}
            if method=="POST":
                if self.headers.get("Origin")!="http://"+host:return self.error(403,"invalid_origin")
                if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/json":
                    return self.error(415,"json_required")
                try:n=int(self.headers.get("Content-Length",""))
                except ValueError:return self.error(400,"invalid_length")
                if not 0<n<=MAX_BODY:return self.error(413,"invalid_body_size")
                data=self.rfile.read(n);headers["Content-Type"]="application/json"
                idem=self.headers.get("Idempotency-Key")
                if idem:
                    if not re.fullmatch(ID,idem):return self.error(400,"invalid_idempotency_key")
                    headers["Idempotency-Key"]=idem
            conn=http.client.HTTPConnection("127.0.0.1",api_port,timeout=10)
            try:
                conn.request(method,u.path+("?" + u.query if u.query else ""),body=data,headers=headers)
                res=conn.getresponse();b=res.read(MAX_RESPONSE+1)
                if len(b)>MAX_RESPONSE:return self.error(413,"response_too_large")
                if not res.getheader("Content-Type","").startswith("application/json"):
                    return self.error(502,"unexpected_upstream_response")
                return self.respond(res.status,b)
            except (OSError,http.client.HTTPException):return self.error(502,"research_api_unavailable")
            finally:conn.close()
        def do_GET(self):self.dispatch("GET")
        def do_POST(self):self.dispatch("POST")
    return ThreadingHTTPServer(("127.0.0.1",port),Handler)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--api-port",type=int,default=8765);p.add_argument("--port",type=int,default=8766)
    a=p.parse_args()
    with create_server(os.environ.get("QUANT_API_TOKEN",""),os.environ.get("QUANT_DASHBOARD_PASSWORD",""),a.api_port,a.port) as s:
        print(f"Dashboard: http://127.0.0.1:{s.server_port}",flush=True);s.serve_forever()
if __name__=="__main__":main()

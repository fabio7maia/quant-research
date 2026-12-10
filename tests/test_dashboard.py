import base64
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from dashboard.server import create_server
from research_api.server import create_server as create_api

TOKEN="api-test-token-12345678901234567890123456"
PASSWORD="dashboard-test-password-1234567890123456"

class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        registry=root/"registry.json";registry.write_text("{}")
        self.upstream=create_api(root,registry,TOKEN,port=0)
        self.serve(self.upstream)
        self.dashboard=create_server(TOKEN,PASSWORD,self.upstream.server_port,0)
        self.serve(self.dashboard)
        self.url=f"http://127.0.0.1:{self.dashboard.server_port}"
    def serve(self,server):
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        self.addCleanup(server.server_close);self.addCleanup(t.join,3);self.addCleanup(server.shutdown)
    def request(self,path,body=None,auth=True,origin=None,host=None):
        headers={}
        if auth:headers["Authorization"]="Basic "+base64.b64encode(("research:"+PASSWORD).encode()).decode()
        if origin is not None:headers["Origin"]=origin
        if host is not None:headers["Host"]=host
        raw=None
        if body is not None:raw=json.dumps(body).encode();headers["Content-Type"]="application/json"
        q=urllib.request.Request(self.url+path,data=raw,headers=headers)
        try:
            with urllib.request.urlopen(q,timeout=5) as res:return res.status,res.read(),res.headers
        except urllib.error.HTTPError as ex:return ex.code,ex.read(),ex.headers
    def test_assets_authenticated_and_no_token(self):
        self.assertEqual(self.request("/",auth=False)[0],401)
        for p in ("/","/app.js","/style.css"):
            status,body,headers=self.request(p)
            self.assertEqual(status,200)
            self.assertNotIn(TOKEN.encode(),body)
            self.assertNotIn(PASSWORD.encode(),body)
            self.assertIn("script-src 'self'",headers["Content-Security-Policy"])
        self.assertEqual(self.request("/",host="evil.example")[0],403)
    def test_proxy_allowlist_and_origin(self):
        status,body,_=self.request("/v1/health")
        self.assertEqual(status,200);self.assertEqual(json.loads(body)["scope"],"research_only")
        self.assertEqual(self.request("/v1/datasets")[0],200)
        self.assertEqual(self.request("/v1/trading/orders",{})[0],404)
        self.assertEqual(self.request("/v1/jobs",{"kind":"benchmark","dataset":"nope"},origin="https://evil.example")[0],403)
        self.assertEqual(self.request("/v1/jobs",{"kind":"benchmark","dataset":"nope"},origin=self.url)[0],404)
        self.assertEqual(self.request("/v1/jobs?limit=1")[0],200)
    def test_credentials_must_be_separate(self):
        with self.assertRaises(ValueError):create_server(TOKEN,TOKEN,8765,0)
if __name__=="__main__":unittest.main()

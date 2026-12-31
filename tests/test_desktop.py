import http.client
import json
import re
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import desktop


class ProbeHandler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(204)
        self.end_headers()
    def log_message(self, *_):
        pass


class DesktopTests(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(desktop.parse_probe({"label":"wifi","targets":["example.com","example.com"],"samples":3}),
                         ("wifi",["https://example.com/"],3))
        for bad in ({}, {"label":"wifi","targets":["https://x/?password=abc"]},
                    {"label":"wifi","targets":["x"],"samples":True}):
            with self.assertRaises(ValueError):
                desktop.parse_probe(bad)

    def test_local_dashboard_and_probe(self):
        with desktop.LocalServer(0) as app, ThreadingHTTPServer(("127.0.0.1",0),ProbeHandler) as target:
            for server in (app,target):
                threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                conn=http.client.HTTPConnection("127.0.0.1",app.server_port,timeout=10)
                conn.request("GET","/")
                response=conn.getresponse();html=response.read().decode()
                self.assertEqual(response.status,200)
                self.assertIn("LinkCompare",html)
                token=re.search(r'name="linkcompare-token" content="([^"]+)"',html).group(1)
                payload=json.dumps({"label":"local","targets":[f"http://127.0.0.1:{target.server_port}"],"samples":1})
                conn.request("POST","/api/probe",payload,{"Content-Type":"application/json"})
                forbidden=conn.getresponse();self.assertEqual(forbidden.status,403);forbidden.read()
                conn.request("POST","/api/probe",payload,{"Origin":app.origin,"X-LinkCompare-Token":token,"Content-Type":"application/json"})
                success=conn.getresponse();self.assertEqual(success.status,200)
                result=json.loads(success.read());self.assertEqual(result["rows"][0]["http_status"],204)
                self.assertEqual(result["summary"][result["targets"][0]]["http_response_pct"],100)
                conn.close()
            finally:
                app.shutdown();target.shutdown()


if __name__=="__main__":
    unittest.main()

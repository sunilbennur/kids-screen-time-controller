import base64
import http.client
from http.server import ThreadingHTTPServer
import json
import tempfile
import threading
import unittest
from urllib.parse import urlencode
import bridge, dashboard
from core import Controller, Store, secret_hash
from test_core import FakeScheduler

class HttpTests(unittest.TestCase):
    def setup_server(self, module):
        saved=module.control
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        module.control=Controller(Store(temp.name),FakeScheduler())
        self.addCleanup(setattr,module,"control",saved)
        server=ThreadingHTTPServer(("127.0.0.1",0),module.Handler)
        server.token="test-only-token"
        worker=threading.Thread(target=server.serve_forever,daemon=True); worker.start()
        self.addCleanup(server.server_close); self.addCleanup(worker.join,2); self.addCleanup(server.shutdown)
        return server.server_address[1],module.control
    def request(self,port,method,path,body=None,headers=None):
        with_connection=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        try:
            with_connection.request(method,path,body=body,headers=headers or {})
            resp=with_connection.getresponse()
            return resp.status,resp.read()
        finally: with_connection.close()
    def test_bridge_auth_and_observation(self):
        port,c=self.setup_server(bridge)
        self.assertEqual(self.request(port,"GET","/health")[0],403)
        headers={"Host":"127.0.0.1:47632","X-Kids-Token":"test-only-token","Content-Type":"application/json"}
        self.assertEqual(self.request(port,"GET","/health",headers=headers)[0],200)
        self.assertEqual(self.request(port,"POST","/observe",body='[]',headers=headers)[0],400)
        c.start(20,0)
        result=self.request(port,"POST","/observe",body=json.dumps({"active":"AAAAAAAAAAA"}),headers=headers)
        self.assertEqual(result[0],200)
        self.assertEqual(json.loads(result[1])["mode"],"armed")
        self.assertEqual(self.request(port,"POST","/observe",body='{}',headers={"Host":"evil.example","X-Kids-Token":"test-only-token"})[0],403)
    def test_dashboard_auth_csrf_and_commands(self):
        port,c=self.setup_server(dashboard)
        c.setting("dashboard_hash",secret_hash("example-test-passphrase"))
        self.assertEqual(self.request(port,"GET","/")[0],401)
        headers={"Authorization":"Basic "+base64.b64encode(b"parent:example-test-passphrase").decode(),
                 "Content-Type":"application/x-www-form-urlencoded"}
        self.assertEqual(self.request(port,"GET","/",headers=headers)[0],200)
        self.assertEqual(self.request(port,"POST","/",body="action=hibernate",headers=headers)[0],403)
        self.assertFalse(c.status()["active"])
        body=urlencode({"csrf":dashboard.csrf,"action":"start","minutes":"30","switches":"2"})
        self.assertEqual(self.request(port,"POST","/",body=body,headers=headers)[0],303)
        self.assertEqual(c.status()["allowedSwitches"],2)
        self.assertEqual(self.request(port,"POST","/",body=urlencode({"csrf":dashboard.csrf,"action":"arbitrary"}),headers=headers)[0],400)

if __name__=="__main__": unittest.main()

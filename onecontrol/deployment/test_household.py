import json
import os
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
import uvicorn
from fastapi.testclient import TestClient
from .household import create_lab


class Lab(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"test.json"
        self.data=json.loads(Path(__file__).with_name("lab_example.json").read_text())
        self.app=create_lab(self.path,"fixture")
        self.c=TestClient(self.app,base_url="http://localhost")
        self.addCleanup(self.c.close)

    def get(self):
        self.path.write_text(json.dumps(self.data))
        return self.c.get("/snapshot",headers={"Authorization":"Bearer fixture"})

    def test_no_actions(self):
        self.assertEqual(self.c.get("/snapshot").status_code,403)
        for route in ("/physical","/commands","/phone","/snapshot"):
            self.assertIn(self.c.post(route,json={}).status_code,(404,405))

    def test_missing_and_zero(self):
        r=self.get().json()
        self.assertEqual(r["assets"][0]["watts"],0)
        self.assertIsNone(r["assets"][0]["total"])
        self.assertEqual(r["days"][0]["total"],1)
        self.data["feeder"]["records"]=[]
        self.assertEqual(self.get().json()["days"],[])

    def test_reject(self):
        f=self.data["feeder"]
        f["records"]*=2
        self.assertEqual(self.get().status_code,422)
        f["records"].pop()
        f["records"][0]["at"]="2035-01-01T10:00+00:00"
        self.assertEqual(self.get().status_code,422)
        f["records"]=[]
        f["secret"]="private"
        r=self.get()
        self.assertEqual(r.status_code,422)
        self.assertNotIn("private",r.text)

    @unittest.skipUnless(os.getenv("HDM_CHROME"),"Chromium required")
    def test_touch(self):
        from playwright.sync_api import sync_playwright,expect
        self.get()
        with socket.socket() as sock,sync_playwright() as pw:
            sock.bind(("127.0.0.1",0))
            server=uvicorn.Server(uvicorn.Config(self.app,log_level="error"))
            thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:break
                    time.sleep(.02)
                b=pw.chromium.launch(executable_path=os.environ["HDM_CHROME"])
                p=b.new_page(viewport={"width":360,"height":780},has_touch=True,is_mobile=True)
                p.set_default_timeout(4500)
                p.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/")
                p.locator("input").fill("fixture")
                p.locator("button").tap()
                expect(p.locator("article")).to_have_count(7)
                p.locator("summary").tap()
                expect(p.locator("details p")).to_be_visible()
                self.assertTrue(p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                p.get_by_text("退出",exact=True).tap()
                expect(p.locator("input")).to_be_visible()
                b.close()
            finally:
                server.should_exit=True
                thread.join(4)

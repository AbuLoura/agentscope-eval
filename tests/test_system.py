"""Exercise ASGI messages directly. No TCP server or HTTP client is required."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from agentscope import storage
from agentscope.dataset import ROOT
from agentscope.experiment import run_experiment
from agentscope.api import app

async def request(url,body=None):
    raw=json.dumps(body).encode()
    scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1",
           "path":url,"scheme":"http","method":"GET" if body is None else "POST",
           "query_string":b"","headers":[(b"content-type",b"application/json")],"root_path":""}
    sent=[]
    async def send(message):
        sent.append(message)
    async def receive():
        return {"type":"http.request","body":raw,"more_body":False}
    await app(scope,receive,send)
    return sent[0]["status"],json.loads(b"".join(e.get("body",b"") for e in sent[1:]))

class Isolated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        patcher=patch.dict("os.environ",AGENTSCOPE_DB=str(Path(cls.temp.name)/"temp.db"))
        patcher.start()
        cls.addClassCleanup(patcher.stop)
        run_experiment(export=False)

class Integration(Isolated):
    def test_persistence(self):
        self.assertEqual(len(storage.frame(1)),1080)
        self.assertEqual(storage.select("PRAGMA foreign_key_check"),[])
        self.assertEqual(storage.select("PRAGMA integrity_check"),[("ok",)])
        self.assertEqual(len(storage.replay(1,"F27-1-EN")["agents"]),3)

    def test_reads(self):
        for path in ["health","agents","experiments","experiments/1","metrics","failures","tasks/F05-1-EN"]:
            with self.subTest(path=path):
                status,data=asyncio.run(request("/"+path))
                self.assertEqual(status,200)
                self.assertTrue(data["data"])

    def test_errors(self):
        for url,body,code in [("/tasks/bad",None,404),("/experiments/9",None,404),
              ("/playground",{"text":""},422),("/evaluate",{"task_id":"bad"},422),
              ("/playground",{"text":"x","customer":9},422)]:
            self.assertEqual(asyncio.run(request(url,body))[0],code)

    def test_eval(self):
        status,data=asyncio.run(request("/evaluate",{"task_id":"F27-1-EN","agent":"C"}))
        self.assertEqual(status,200)
        self.assertTrue(data["data"]["recovered"])

    def test_playground_isolation(self):
        before=storage.select("SELECT count(*) FROM events")
        status,data=asyncio.run(request("/playground",{"text":"Refund TX-1001","condition":"lost_ack"}))
        self.assertEqual(status,200)
        self.assertEqual(len(data["data"]["runs"]["C"]["effects"]),1)
        self.assertEqual(before,storage.select("SELECT count(*) FROM events"))

class Dashboard(Isolated):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.at=AppTest.from_file(str(ROOT/"dashboard.py"),default_timeout=45).run()
        self.assertFalse(self.at.exception)

    def test_pages(self):
        for page in self.at.radio[0].options:
            self.at.radio[0].set_value(page).run()
            self.assertFalse(self.at.exception,page)

    def test_play(self):
        self.at.radio[0].set_value("Playground").run()
        self.at.button[0].click().run()
        self.assertFalse(self.at.exception)
        self.assertTrue(len(self.at.expander)>3)

    def test_filters_and_download(self):
        self.at.selectbox(key="language").set_value("Arabic").run()
        self.assertIn("96 tasks",self.at.caption[0].value)
        self.at.selectbox(key="category").set_value("invoice").run()
        self.assertFalse(self.at.exception)
        self.at.download_button[0].click().run()
        self.assertFalse(self.at.exception)
        self.at.radio[0].set_value("Dataset & methods").run()
        self.assertEqual(len(self.at.download_button),3)

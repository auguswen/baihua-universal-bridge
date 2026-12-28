import json
import tempfile
import unittest
from unittest.mock import patch
from bridge import ub09 as b
from bridge.queue import FileQueue
from bridge.worker import Worker
from bridge.cli import DEFAULT_CONFIG, main

class BoardTest(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.q=FileQueue(d.name)
        self.c={"id":b.CID,"user":{"id":103864564},"body":"fixture",
                "issue_url":"https://api.github.com/"+b.API+"/119","updated_at":"2026-12-28T14:19:31Z"}
        p=patch.object(b,"DIGEST",b.hashlib.sha256(b"fixture").hexdigest())
        p.start()
        self.addCleanup(p.stop)

    def test_changed_or_foreign(self):
        self.assertTrue(b.approved(self.c))
        for change in [dict(body="changed"),dict(user={"id":1}),dict(updated_at="later"),dict(id=2)]:
            self.assertFalse(b.approved(dict(self.c,**change)))

    def test_low_and_retry(self):
        def fake_build(folder,source):
            folder.mkdir()
            (folder/"Tile.cs").write_text(source)
            (folder/"build.log").write_text("diagnostic")
            return "compile failed" if folder.name=="1" else "fixture built"
        with patch.object(b,"api",return_value=self.c) as api,patch.object(b,"build",fake_build),patch("urllib.request.urlopen") as url:
            url.return_value.__enter__.return_value.read.return_value=json.dumps(
                {"model":b.MODEL,"message":{"content":"fixture source"}}).encode()
            for i in (1,2):
                self.assertFalse(b.tick(self.q))
                self.assertFalse(b.tick(self.q))
                result=Worker(self.q,DEFAULT_CONFIG).run_once()
                self.assertEqual(result["status"],"succeeded")
                req=json.loads(url.call_args.args[0].data)
                self.assertEqual(req["think"],"low")
                if i==2:self.assertIn("diagnostic",req["messages"][0]["content"])
            self.assertTrue(b.tick(self.q))
            self.assertTrue(b.tick(self.q))
            self.assertEqual(len([x for x in api.call_args_list if len(x.args)==2]),2)
            self.assertEqual(url.call_count,2)

    def test_cli(self):
        args=["--config",str(self.q.root/"cfg"),"--data",str(self.q.root),"submit",
              "--from","gpt","--to","wen","--model",b.MODEL,"--adapter","ollama",
              "--task","hello","--accept","ok","--think","low"]
        with patch("builtins.print"):main(args)
        self.assertEqual(self.q.claim_next()[0]["think"],"low")

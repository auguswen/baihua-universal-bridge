import json, os, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bridge.queue import FileQueue
from bridge.schema import new_task, validate_task
from bridge.worker import Worker
from bridge.adapters import CliAdapter

CFG={"allowed_senders":["xiaomi","gpt"],"allowed_models":["mock-model","gpt-oss:20b"],
     "allowed_cli_commands":["codex"],"adapters":{"mock":{"output":"ok","tool_calls":1}}}
def task(**kw):
    d=dict(sender="xiaomi",to="gpt",requested_model="mock-model",task="做計算機",
           acceptance_criteria=["測試通過"]); d.update(kw); return new_task(**d)

class T(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.mkdtemp(); self.q=FileQueue(self.tmp)
    def test_schema_ok(self): validate_task(task())
    def test_schema_missing(self):
        t=task(); del t["requested_model"]; self.assertRaises(ValueError,validate_task,t)
    def test_schema_empty_acceptance(self): self.assertRaises(ValueError,lambda:task(acceptance_criteria=[]))
    def test_submit_claim_finish(self):
        t=task(); self.q.submit(t); r=Worker(self.q,CFG).run_once()
        self.assertEqual(r["status"],"succeeded"); self.assertEqual(self.q.status(t["task_id"])["location"],"outbox")
    def test_ack_and_heartbeat(self):
        t=task(); self.q.submit(t); Worker(self.q,CFG).run_once()
        self.assertTrue((Path(self.tmp)/"ack"/f"{t['task_id']}.json").exists())
        hb=json.loads((Path(self.tmp)/"heartbeat.json").read_text()); self.assertEqual(hb["actual_model"],"mock-model")
    def test_model_mismatch_stops(self):
        cfg=dict(CFG,adapters={"mock":{"actual_model":"devstral-32k:24b","output":"x","tool_calls":1}})
        t=task(requested_model="gpt-oss:20b"); self.q.submit(t); r=Worker(self.q,cfg).run_once()
        self.assertEqual(r["status"],"failed"); self.assertIn("model_mismatch",r["error"])
        self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
    def test_zero_output_stops_no_retry(self):
        cfg=dict(CFG,adapters={"mock":{"output":"","tool_calls":0}})
        t=task(); self.q.submit(t); w=Worker(self.q,cfg); r=w.run_once()
        self.assertIn("zero_output",r["error"]); self.assertIsNone(w.run_once())
    def test_allowlist_sender(self):
        t=task(sender="stranger"); self.q.submit(t); r=Worker(self.q,CFG).run_once()
        self.assertEqual(r["status"],"rejected")
    def test_allowlist_model(self):
        t=task(requested_model="evil:1b"); self.q.submit(t); r=Worker(self.q,CFG).run_once()
        self.assertEqual(r["status"],"rejected")
    def test_duplicate_rejected(self):
        t=task(); self.q.submit(t); self.assertRaises(ValueError,self.q.submit,t)
    def test_recover_processing(self):
        t=task(max_attempts=2); t["attempts"]=1; self.q.submit(t)
        claimed,proc=self.q.claim_next(); os.utime(proc,(time.time()-9999,)*2)
        self.assertEqual(self.q.recover(60),1); self.assertEqual(self.q.status(t["task_id"])["location"],"inbox")
    def test_recover_exhausted_to_dead(self):
        t=task(); t["attempts"]=1; self.q.submit(t); _,proc=self.q.claim_next()
        os.utime(proc,(time.time()-9999,)*2); self.q.recover(60)
        self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
    def test_cli_allowlist(self):
        self.assertRaises(ValueError,lambda:CliAdapter(["rm","-rf"],"m",["codex"]))
    def test_cli_mismatch_preflight(self):
        a=CliAdapter(["codex"],"devstral-32k:24b",["codex"])
        r=a.run(task(requested_model="gpt-oss:20b")); self.assertEqual(r.actual_model,"devstral-32k:24b"); self.assertEqual(r.output,"")
    def test_result_has_evidence_and_models(self):
        t=task(); self.q.submit(t); r=Worker(self.q,CFG).run_once()
        self.assertEqual(r["requested_model"],r["actual_model"]); self.assertIn("evidence",r)
    def test_empty_queue(self): self.assertIsNone(Worker(self.q,CFG).run_once())
if __name__=="__main__": unittest.main()

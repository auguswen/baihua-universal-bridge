import json, os, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from bridge.queue import FileQueue
from bridge.schema import new_task, validate_task
from bridge.worker import Worker
from bridge.adapters import CliAdapter, OllamaAdapter, OpenAICompatAdapter
import bridge.adapters as adapters_mod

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
        t=task(max_attempts=2); t["attempts"]=0; self.q.submit(t)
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

    # --- GPT 2026-12-28 回歸 ---
    def _fake_urlopen(self,payload):
        class R:
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def read(self): return json.dumps(payload).encode()
        return lambda req,timeout=None: R()
    def test_ollama_missing_model_not_substituted(self):
        orig=adapters_mod.urllib.request.urlopen
        adapters_mod.urllib.request.urlopen=self._fake_urlopen({"message":{"content":"hello"}})
        try: r=OllamaAdapter().run(task(requested_model="gpt-oss:20b"))
        finally: adapters_mod.urllib.request.urlopen=orig
        self.assertIsNone(r.actual_model); self.assertEqual(r.output,"hello"); self.assertEqual(r.tool_calls,0)
    def test_openai_missing_model_not_substituted(self):
        orig=adapters_mod.urllib.request.urlopen
        adapters_mod.urllib.request.urlopen=self._fake_urlopen({"choices":[{"message":{"content":"hi"}}]})
        try: r=OpenAICompatAdapter("http://x/v1").run(task(requested_model="gpt-oss:20b"))
        finally: adapters_mod.urllib.request.urlopen=orig
        self.assertIsNone(r.actual_model)
    def test_worker_unknown_identity_stops_dead(self):
        cfg=dict(CFG,adapters={"mock":{"actual_model":"","output":"x","tool_calls":1}})
        t=task(); self.q.submit(t); r=Worker(self.q,cfg).run_once()
        self.assertEqual(r["status"],"failed"); self.assertIn("model_identity_unknown",r["error"])
        self.assertIsNone(r["actual_model"]); self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
    def test_cli_plain_text_not_tool_call(self):
        a=CliAdapter([sys.executable,"-c","print('hello')"],"mock-model",[sys.executable])
        r=a.run(task()); self.assertEqual(r.output,"hello"); self.assertEqual(r.tool_calls,0)
    def test_cli_structured_tool_event_counted(self):
        code="import json;print(json.dumps({'type':'tool_call','name':'x'}));print('done')"
        a=CliAdapter([sys.executable,"-c",code],"mock-model",[sys.executable])
        r=a.run(task()); self.assertEqual(r.tool_calls,1)
    def test_attempts_persisted_on_claim(self):
        t=task(max_attempts=3); self.q.submit(t); claimed,proc=self.q.claim_next()
        on_disk=json.loads(Path(proc).read_text())
        self.assertEqual(claimed["attempts"],1); self.assertEqual(on_disk["attempts"],1)
    def test_recover_after_claim_uses_persisted_attempts(self):
        t=task(max_attempts=1); self.q.submit(t); _,proc=self.q.claim_next()
        os.utime(proc,(time.time()-9999,)*2); self.q.recover(60)
        self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
if __name__=="__main__": unittest.main()

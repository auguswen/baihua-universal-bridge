import json, os, sys, tempfile, threading, time, unittest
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

    # --- GPT UB-20261228-02 回歸 ---
    def test_mock_cannot_satisfy_real_model(self):
        t=task(requested_model="gpt-oss:20b"); self.q.submit(t); r=Worker(self.q,CFG).run_once()
        self.assertEqual(r["status"],"failed"); self.assertEqual(r["actual_model"],"mock-model")
        self.assertIn("mock_simulated",r["error"]); self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
    def test_mock_configured_impersonation_blocked(self):
        cfg=dict(CFG,adapters={"mock":{"actual_model":"gpt-oss:20b","output":"ok","tool_calls":1}})
        t=task(requested_model="gpt-oss:20b"); self.q.submit(t); r=Worker(self.q,cfg).run_once()
        self.assertEqual(r["status"],"failed"); self.assertIn("mock_simulated",r["error"])
    def test_duplicate_after_succeeded_rejected_keeps_first(self):
        t=task(); self.q.submit(t); w=Worker(self.q,CFG); r1=w.run_once()
        self.assertEqual(r1["status"],"succeeded")
        self.assertRaises(ValueError,self.q.submit,t)
        self.assertIsNone(w.run_once())
        kept=json.loads((Path(self.tmp)/"outbox"/f"{t['task_id']}.json").read_text())
        self.assertEqual(kept["finished_at"],r1["finished_at"])
    def test_duplicate_in_dead_rejected(self):
        cfg=dict(CFG,adapters={"mock":{"output":"","tool_calls":0}})
        t=task(); self.q.submit(t); Worker(self.q,cfg).run_once()
        self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
        self.assertRaises(ValueError,self.q.submit,t)
    def test_cli_nonzero_exit_failed(self):
        code="import sys;print('partial');print('boom',file=sys.stderr);sys.exit(1)"
        cfg=dict(CFG,allowed_cli_commands=[sys.executable],
                 adapters={"cli":{"command":[sys.executable,"-c",code],"actual_model":"mock-model"}})
        t=task(adapter="cli"); self.q.submit(t); r=Worker(self.q,cfg).run_once()
        self.assertEqual(r["status"],"failed"); self.assertIn("cli_nonzero_exit",r["error"])
        self.assertEqual(r["evidence"]["returncode"],1); self.assertIn("boom",r["evidence"]["stderr"])
        self.assertEqual(r["output"],"partial"); self.assertEqual(self.q.status(t["task_id"])["location"],"dead")
    def test_recover_to_dead_status_synced(self):
        t=task(); self.q.submit(t); _,proc=self.q.claim_next()
        os.utime(proc,(time.time()-9999,)*2); self.q.recover(60)
        st=self.q.status(t["task_id"]); self.assertEqual(st["location"],"dead"); self.assertEqual(st["status"],"dead")
    def test_recover_to_inbox_status_pending_ack_not_masking(self):
        t=task(max_attempts=2); self.q.submit(t); claimed,proc=self.q.claim_next()
        self.q.write_ack({"task_id":t["task_id"],"status":"acked","requested_model":"mock-model","actual_model":"mock-model"})
        os.utime(proc,(time.time()-9999,)*2); self.q.recover(60)
        st=self.q.status(t["task_id"]); self.assertEqual(st["location"],"inbox"); self.assertEqual(st["status"],"pending")
    # --- GPT UB-20261228-04 常駐恢復回歸 ---
    def _wait_location(self,task_id,location,timeout=8):
        deadline=time.time()+timeout
        while time.time()<deadline:
            if self.q.status(task_id)["location"]==location: return True
            time.sleep(0.05)
        return False
    def test_run_forever_recovers_after_lease_without_second_restart(self):
        # 租期前重啟：舊任務 claim 後 worker 中斷，mtime 仍新鮮；新 worker 常駐迴圈
        # 必須在租期到期後自動 recover 並完成，不得卡 processing、不得需要二次重啟。
        cfg=dict(CFG,lease_seconds=1)
        t=task(max_attempts=2); self.q.submit(t); self.q.claim_next()  # 模擬中斷，attempts=1
        w=Worker(self.q,cfg); th=threading.Thread(target=w.run_forever,kwargs={"poll_seconds":0.05},daemon=True)
        th.start()
        try:
            self.assertTrue(self._wait_location(t["task_id"],"outbox"),
                            f"stuck at {self.q.status(t['task_id'])['location']}")
            self.assertEqual(self.q.status(t["task_id"])["status"],"succeeded")
        finally: w.stop(); th.join(timeout=2)
    def test_run_forever_recover_exhausted_to_dead_without_second_restart(self):
        cfg=dict(CFG,lease_seconds=1)
        t=task(max_attempts=1); self.q.submit(t); self.q.claim_next()  # attempts=1 已耗盡
        w=Worker(self.q,cfg); th=threading.Thread(target=w.run_forever,kwargs={"poll_seconds":0.05},daemon=True)
        th.start()
        try:
            self.assertTrue(self._wait_location(t["task_id"],"dead"),
                            f"stuck at {self.q.status(t['task_id'])['location']}")
            self.assertEqual(self.q.status(t["task_id"])["status"],"dead")
        finally: w.stop(); th.join(timeout=2)
    def test_alive_long_task_not_stolen_by_periodic_recover(self):
        # 存活長任務執行超過租期：續租保持 processing 新鮮，另一 worker 的定期
        # recover 不得誤重派；最終由原 worker 完成且只執行一次。
        code="import time;time.sleep(2.5);print('done')"
        cfg=dict(CFG,lease_seconds=1,allowed_cli_commands=[sys.executable],
                 adapters={"cli":{"command":[sys.executable,"-c",code],"actual_model":"mock-model"}})
        t=task(adapter="cli",max_attempts=2); self.q.submit(t)
        owner=Worker(self.q,cfg,"owner"); result={}
        th=threading.Thread(target=lambda:result.update(r=owner.run_once()),daemon=True); th.start()
        self.assertTrue(self._wait_location(t["task_id"],"processing"))
        watcher=Worker(self.q,cfg,"watcher")
        wth=threading.Thread(target=watcher.run_forever,kwargs={"poll_seconds":0.05},daemon=True); wth.start()
        try:
            th.join(timeout=8); self.assertFalse(th.is_alive())
            self.assertEqual(result["r"]["status"],"succeeded")
            self.assertEqual(self.q.status(t["task_id"])["location"],"outbox")
        finally: watcher.stop(); wth.join(timeout=2)
if __name__=="__main__": unittest.main()

class TestDefaultLaunch(unittest.TestCase):
    def test_no_args_defaults_to_worker_windows(self):
        from bridge.cli import default_worker_args
        args=default_worker_args([],base_dir=r"D:\AI\baihua-universal-bridge",platform="win32")
        self.assertEqual(args[-1],"worker")
        self.assertIn(r"E:\AI_Data\BridgeData",args)
        self.assertTrue(any(a.endswith("config.json") for a in args))
    def test_explicit_args_unchanged(self):
        from bridge.cli import default_worker_args
        self.assertEqual(default_worker_args(["--help"]),"--help".split())

class TestConfigFailClosed(unittest.TestCase):
    def test_missing_config_created_with_allowlists(self):
        from bridge.cli import load_config
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"; cfg=load_config(p)
            self.assertTrue(p.exists()); self.assertTrue(cfg["allowed_senders"]); self.assertTrue(cfg["allowed_models"])
    def test_empty_allowlist_refused(self):
        from bridge.cli import load_config
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"config.json"; p.write_text('{"allowed_senders":[],"allowed_models":[]}')
            self.assertRaises(SystemExit,load_config,p)
    def test_worker_no_config_rejects(self):
        with tempfile.TemporaryDirectory() as d:
            q=FileQueue(d); t=task(); q.submit(t); r=Worker(q,{}).run_once()
            self.assertEqual(r["status"],"rejected"); self.assertIn("fail-closed",r["error"])

"""Worker：ack→模型一致性檢查→執行→零產出偵測→result+evidence。
requested≠actual 立即報錯停止；零產出/零工具呼叫不無限重派（max_attempts 預設1）。"""
from __future__ import annotations
import logging, os, threading, time
from pathlib import Path
from .adapters import build_adapter
from .schema import make_ack, make_result
log=logging.getLogger("bridge")

class Worker:
    def __init__(self,queue,cfg=None,worker_id="worker-1"):
        self.q=queue; self.cfg=cfg or {}; self.worker_id=worker_id
        self._stop=threading.Event()
    def stop(self): self._stop.set()
    def _lease_seconds(self): return float(self.cfg.get("lease_seconds",600))
    def _renew_lease(self,proc,stop):
        # 存活長任務定期續租（更新 processing mtime），避免其他 worker 誤判逾租重派；
        # worker 被強制中斷後續租停止，mtime 老化，租期到後由常駐迴圈自動 recover。
        interval=max(0.05,min(5.0,self._lease_seconds()/3.0))
        while not stop.wait(interval):
            try: os.utime(proc,None)
            except OSError: return
    def _allowed(self,task):
        senders=self.cfg.get("allowed_senders"); models=self.cfg.get("allowed_models")
        # fail-closed：缺設定/空白名單一律拒絕，不跳過白名單
        if not senders: return "allowed_senders not configured (fail-closed)"
        if not models: return "allowed_models not configured (fail-closed)"
        if task["from"] not in senders: return "sender not in allowlist"
        if task["requested_model"] not in models: return "model not in allowlist"
        return None
    def run_once(self):
        self.q.heartbeat(self.worker_id)
        task,proc=self.q.claim_next()
        if task is None: return None
        # 跨狀態去重：已有最終結果（outbox/dead）不得重跑 adapter、不得覆寫首次結果
        existing=self.q.existing_result(task["task_id"])
        if existing is not None:
            if proc and Path(proc).exists(): Path(proc).unlink()
            log.error("duplicate_task_id task=%s kept_first_result",task["task_id"]); return existing
        # attempts 已由 claim_next 持久化 +1
        err=self._allowed(task)
        if err:
            r=make_result(task,"rejected",None,error=err); self.q.dead(task,proc,r); return r
        try: adapter=build_adapter(self.cfg,task)
        except Exception as e:
            r=make_result(task,"failed",None,error=f"adapter_error:{e}"); self.q.dead(task,proc,r); return r
        # CLI 等可預知 actual 的 adapter 先檢查，不一致不執行
        pre=getattr(adapter,"actual_model",None)
        self.q.write_ack(make_ack(task,pre))
        if pre is not None and pre!=task["requested_model"]:
            r=make_result(task,"failed",pre,error="model_mismatch:requested!=actual, stopped")
            self.q.dead(task,proc,r); log.error("model_mismatch task=%s",task["task_id"]); return r
        renew_stop=threading.Event()
        renewer=threading.Thread(target=self._renew_lease,args=(proc,renew_stop),daemon=True)
        renewer.start()
        try: res=adapter.run(task)
        except Exception as e:
            r=make_result(task,"failed",pre,error=f"adapter_error:{type(e).__name__}:{e}")
            self.q.dead(task,proc,r); return r
        finally:
            renew_stop.set(); renewer.join(timeout=1)
        self.q.write_ack(make_ack(task,res.actual_model))
        if not res.actual_model:
            r=make_result(task,"failed",None,res.output,error="model_identity_unknown: actual_model missing, stopped without substituting requested_model",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); log.error("model_identity_unknown task=%s",task["task_id"]); return r
        # Mock 模擬身分不得滿足真模型請求，即使設定把 actual 寫成真模型名
        if res.evidence.get("mock") and not str(task["requested_model"]).startswith("mock"):
            r=make_result(task,"failed",res.actual_model,res.output,res.evidence,
                          error="model_mismatch:mock_simulated_identity_cannot_satisfy_requested_model",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); log.error("mock_impersonation task=%s",task["task_id"]); return r
        if res.actual_model!=task["requested_model"]:
            r=make_result(task,"failed",res.actual_model,res.output,error="model_mismatch:requested!=actual, stopped",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); return r
        rc=res.evidence.get("returncode")
        if rc not in (None,0):
            r=make_result(task,"failed",res.actual_model,res.output,res.evidence,
                          error=f"cli_nonzero_exit:returncode={rc}",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); log.error("cli_nonzero_exit task=%s rc=%s",task["task_id"],rc); return r
        if not (res.output or "").strip() and res.tool_calls==0 and not res.evidence.get("files"):
            r=make_result(task,"failed",res.actual_model,"",res.evidence,
                          error="zero_output: no output/tool_calls/files, stopped without infinite retry")
            self.q.dead(task,proc,r); return r
        r=make_result(task,"succeeded",res.actual_model,res.output,res.evidence,tool_calls=res.tool_calls)
        self.q.finish(task,proc,r); self.q.heartbeat(self.worker_id,res.actual_model); return r
    def run_forever(self,poll_seconds=2):
        # UB-20261228-04：recover 不能只在啟動做一次。租期內重啟時舊任務尚未逾租，
        # 若迴圈不再 recover，逾租後仍卡 processing、必須二次重啟。改為每輪迴圈都 recover：
        # 本 worker 執行長任務時迴圈阻塞在 run_once 內且有續租，不會誤搶自己的存活任務；
        # 其他 worker 的存活長任務靠續租保持 mtime 新鮮，也不會被誤重派。
        lease=self._lease_seconds()
        while not self._stop.is_set():
            self.q.recover(lease)
            if self.run_once() is None: self._stop.wait(poll_seconds)

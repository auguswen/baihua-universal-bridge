"""Worker：ack→模型一致性檢查→執行→零產出偵測→result+evidence。
requested≠actual 立即報錯停止；零產出/零工具呼叫不無限重派（max_attempts 預設1）。"""
from __future__ import annotations
import logging, time
from .adapters import build_adapter
from .schema import make_ack, make_result
log=logging.getLogger("bridge")

class Worker:
    def __init__(self,queue,cfg=None,worker_id="worker-1"):
        self.q=queue; self.cfg=cfg or {}; self.worker_id=worker_id
    def _allowed(self,task):
        senders=self.cfg.get("allowed_senders"); models=self.cfg.get("allowed_models")
        if senders and task["from"] not in senders: return "sender not in allowlist"
        if models and task["requested_model"] not in models: return "model not in allowlist"
        return None
    def run_once(self):
        self.q.heartbeat(self.worker_id)
        task,proc=self.q.claim_next()
        if task is None: return None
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
        try: res=adapter.run(task)
        except Exception as e:
            r=make_result(task,"failed",pre,error=f"adapter_error:{type(e).__name__}:{e}")
            self.q.dead(task,proc,r); return r
        self.q.write_ack(make_ack(task,res.actual_model))
        if not res.actual_model:
            r=make_result(task,"failed",None,res.output,error="model_identity_unknown: actual_model missing, stopped without substituting requested_model",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); log.error("model_identity_unknown task=%s",task["task_id"]); return r
        if res.actual_model!=task["requested_model"]:
            r=make_result(task,"failed",res.actual_model,res.output,error="model_mismatch:requested!=actual, stopped",tool_calls=res.tool_calls)
            self.q.dead(task,proc,r); return r
        if not (res.output or "").strip() and res.tool_calls==0 and not res.evidence.get("files"):
            r=make_result(task,"failed",res.actual_model,"",res.evidence,
                          error="zero_output: no output/tool_calls/files, stopped without infinite retry")
            self.q.dead(task,proc,r); return r
        r=make_result(task,"succeeded",res.actual_model,res.output,res.evidence,tool_calls=res.tool_calls)
        self.q.finish(task,proc,r); self.q.heartbeat(self.worker_id,res.actual_model); return r
    def run_forever(self,poll_seconds=2):
        self.q.recover(int(self.cfg.get("lease_seconds",600)))
        while True:
            if self.run_once() is None: time.sleep(poll_seconds)

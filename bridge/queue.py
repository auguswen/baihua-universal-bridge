"""檔案佇列：inbox→processing→outbox，ack/heartbeat/dead。
原子 rename claim；重啟時 processing 逾 lease 的任務依 attempts 恢復或進 dead，不遺失。"""
from __future__ import annotations
import json, os, threading, time, uuid
from pathlib import Path
from .schema import validate_task, now

DIRS=["inbox","processing","outbox","ack","dead"]
class FileQueue:
    def __init__(self,root):
        self.root=Path(root)
        for d in DIRS: (self.root/d).mkdir(parents=True,exist_ok=True)
    def _write(self,path,obj):
        # tmp 檔名唯一（pid+thread+uuid）：多 worker 同寫 heartbeat/同名檔不得互搶 tmp
        tmp=path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
        os.replace(tmp,path)
    def existing_result(self,task_id):
        for d in ["outbox","dead"]:
            p=self.root/d/f"{task_id}.json"
            if p.exists(): return json.loads(p.read_text(encoding="utf-8"))
        return None
    def submit(self,task):
        validate_task(task); p=self.root/"inbox"/f"{task['task_id']}.json"
        # 跨狀態去重：inbox/processing/outbox/dead/ack 任一存在都拒絕重複提交
        for d in DIRS:
            if (self.root/d/f"{task['task_id']}.json").exists():
                raise ValueError(f"duplicate task_id (already in {d})")
        task=dict(task,status="pending",updated_at=now())
        self._write(p,task); return p
    def claim_next(self):
        for p in sorted((self.root/"inbox").glob("*.json")):
            dest=self.root/"processing"/p.name
            try: os.replace(p,dest)
            except FileNotFoundError: continue
            t=json.loads(dest.read_text(encoding="utf-8")); validate_task(t)
            # attempts 持久化：claim 當下 +1 並寫回 processing，異常中斷不重複恢復
            t["attempts"]=int(t.get("attempts",0))+1; t["status"]="running"; t["updated_at"]=now()
            self._write(dest,t); return t,dest
        return None,None
    def write_ack(self,ack): self._write(self.root/"ack"/f"{ack['task_id']}.json",ack)
    def finish(self,task,proc_path,result):
        self._write(self.root/"outbox"/f"{task['task_id']}.json",result)
        if proc_path and Path(proc_path).exists(): Path(proc_path).unlink()
    def dead(self,task,proc_path,result):
        self._write(self.root/"dead"/f"{task['task_id']}.json",result)
        if proc_path and Path(proc_path).exists(): Path(proc_path).unlink()
    def heartbeat(self,worker_id,actual_model=None):
        self._write(self.root/"heartbeat.json",{"worker_id":worker_id,"actual_model":actual_model,"at":now(),"pid":os.getpid()})
    def status(self,task_id):
        # ack 是回執不是目前位置，不得遮蔽 inbox/processing/dead/outbox
        for d in ["outbox","dead","processing","inbox","ack"]:
            p=self.root/d/f"{task_id}.json"
            if p.exists(): return {"task_id":task_id,"location":d,**json.loads(p.read_text(encoding="utf-8"))}
        return {"task_id":task_id,"location":"not_found","status":"not_found"}
    def recover(self,lease_seconds=600):
        recovered=0
        for p in (self.root/"processing").glob("*.json"):
            if time.time()-p.stat().st_mtime<lease_seconds: continue
            t=json.loads(p.read_text(encoding="utf-8"))
            # recover 同步 status 與實際位置，並清掉舊 ack 回執避免遮蔽
            ack=self.root/"ack"/p.name
            if ack.exists(): ack.unlink()
            if int(t.get("attempts",0))<int(t.get("max_attempts",1)):
                t=dict(t,status="pending",actual_model=None,updated_at=now())
                self._write(self.root/"inbox"/p.name,t); p.unlink()
            else:
                t=dict(t,status="dead",error="lease_expired_attempts_exhausted",updated_at=now())
                self._write(self.root/"dead"/p.name,t); p.unlink()
            recovered+=1
        return recovered

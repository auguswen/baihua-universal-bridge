"""任務/回執 JSON schema 驗證（純標準庫）。"""
from __future__ import annotations
import re, uuid
from datetime import datetime, timezone

STATUSES = {"pending","acked","running","succeeded","failed","rejected","dead"}
REQUIRED = ["task_id","from","to","requested_model","task","acceptance_criteria","status","created_at"]
_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def new_task(sender,to,requested_model,task,acceptance_criteria,constraints=None,evidence_required=None,adapter="mock",max_attempts=1,timeout_seconds=300):
    t={"task_id":uuid.uuid4().hex,"from":sender,"to":to,"requested_model":requested_model,
       "actual_model":None,"adapter":adapter,"task":task,"constraints":constraints or [],
       "acceptance_criteria":acceptance_criteria,"evidence_required":evidence_required or ["result","tests_or_files"],
       "status":"pending","attempts":0,"max_attempts":max_attempts,"timeout_seconds":timeout_seconds,
       "created_at":now(),"updated_at":now()}
    validate_task(t); return t

def validate_task(t):
    if not isinstance(t,dict): raise ValueError("task must be object")
    for k in REQUIRED:
        if k not in t or t[k] in (None,""): raise ValueError(f"missing {k}")
    if not _ID.match(str(t["task_id"])): raise ValueError("bad task_id")
    if t["status"] not in STATUSES: raise ValueError("bad status")
    if not isinstance(t["acceptance_criteria"],list) or not t["acceptance_criteria"]:
        raise ValueError("acceptance_criteria must be non-empty list")
    if int(t.get("max_attempts",1))<1: raise ValueError("max_attempts>=1")
    if int(t.get("timeout_seconds",300))<1: raise ValueError("timeout>=1")
    return t

def make_ack(t,actual_model):
    return {"task_id":t["task_id"],"status":"acked","requested_model":t["requested_model"],
            "actual_model":actual_model,"acked_at":now()}

def make_result(t,status,actual_model,output="",evidence=None,error=None,tool_calls=0):
    return {"task_id":t["task_id"],"status":status,"requested_model":t["requested_model"],
            "actual_model":actual_model,"output":output,"tool_calls":tool_calls,
            "evidence":evidence or {},"error":error,"finished_at":now(),
            "acceptance_criteria":t["acceptance_criteria"]}

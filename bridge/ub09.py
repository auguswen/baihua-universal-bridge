"""Opt-in, pinned UB09 job. Never interpret comments as commands."""
import hashlib
import json
import logging
import os
import re
import subprocess
import threading
import time
from pathlib import Path
from .schema import new_task

API = "repos/auguswen/snowflower-ai-studio/issues"
CID = 8153255803
DIGEST = "8962eb44e9fd6f80f27d4fb4b7fe37d50f26af23eb369c62732e33b60b966be4"
MODEL = "gpt-oss:20b"
JOB = "UB09-DEV-01"
PROMPT = """Write only a complete UTF-8 C# 5 .NET Framework 4 Windows Forms source file.
Traditional Chinese title 百花磁磚估算器. Use System, System.Drawing, System.Windows.Forms.
Wall width and height in metres, tile width and height in cm, loss percent.
Show area and ceiling(area*10000*(1+loss/100)/(tileWidth*tileHeight)) using decimal.
Reject blank, nonnumeric, nonpositive dimensions and negative loss. Provide Clear.
Include --test returning zero only if 3x2.4m 30x60cm at 0% gives 40 and 5% gives 42,
1x1m 30x30cm gives 12 at 0%, and invalid inputs are rejected. No markdown."""

def api(path, body=None):
    args = ["gh", "api", path]
    if body is not None:
        args += ["--method", "POST", "--input", "-"]
    result = subprocess.run(args, input=None if body is None else json.dumps({"body":body}).encode(),
                            capture_output=True, check=True, timeout=30)
    return json.loads(result.stdout)

def approved(c):
    return (c.get("id")==CID and c.get("user",{}).get("id")==103864564
            and c.get("issue_url")=="https://api.github.com/"+API+"/119"
            and c.get("updated_at")=="2026-12-28T14:19:31Z"
            and hashlib.sha256(c["body"].replace("\r\n","\n").strip().encode()).hexdigest()==DIGEST)

def build(folder, source):
    folder.mkdir(exist_ok=False)
    cs = folder / "Tile.cs"
    cs.write_text(re.sub(r"^\x60{3}(?:csharp|cs)?\s*|\x60{3}$","",source.strip()),
                  encoding="utf-8-sig")
    compiler = Path(os.environ.get("SystemRoot",r"C:\Windows"))/"Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    if not compiler.is_file():
        return "blocked: csc.exe missing"
    result = subprocess.run([str(compiler),"/nologo","/target:winexe","/platform:x64",
        "/r:System.Windows.Forms.dll","/r:System.Drawing.dll","/out:Tile.exe","Tile.cs"],
        cwd=folder,capture_output=True,timeout=90)
    (folder/"build.log").write_bytes(result.stdout+result.stderr)
    exe = folder/"Tile.exe"
    if result.returncode or not exe.is_file():
        return "compile failed"
    return "built, NOT runtime-tested: Tile.exe SHA256 "+hashlib.sha256(exe.read_bytes()).hexdigest()

def tick(q):
    root = q.root/JOB
    root.mkdir(exist_ok=True)
    if (root/"reported").exists():
        return True
    if not approved(api(f"{API}/comments/{CID}")):
        raise ValueError("unapproved revision")
    for attempt in (1,2):
        name = f"{JOB}-{attempt}"
        r = q.status(name)
        folder = root/str(attempt)
        if r["location"]=="not_found":
            prompt = PROMPT
            if attempt==2:
                log=(root/"1"/"build.log").read_bytes()[:2000].decode(errors="replace")
                prompt+="\nPrevious compilation failed. Return corrected full source.\n"+log
                prompt+="\n"+(root/"1"/"Tile.cs").read_text(encoding="utf-8-sig")[:16000]
            task=new_task("gpt","wen",MODEL,prompt,["build","runtime tests"],adapter="ollama",timeout_seconds=900)
            task.update(task_id=name,think="low")
            q.submit(task)
        if not (root/"acked").exists():
            reply=api(API+"/119/comments",JOB+" received by local bridge; requested gpt-oss:20b LOW")
            (root/"acked").write_text(str(reply["id"]))
        if r["location"] not in ("dead","outbox"):
            return False
        status="failed or rejected; inspect local result"
        if (r["location"]=="outbox" and r["status"]=="succeeded" and r.get("actual_model")==MODEL
            and r.get("requested_model")==MODEL and r.get("evidence",{}).get("adapter")=="ollama"
            and r["evidence"].get("think_sent")=="low" and r.get("output","").strip()):
            record=root/f"build-{attempt}.json"
            if not record.exists():
                if folder.exists():
                    outcome="blocked: interrupted build; inspect locally"
                else:
                    outcome=build(folder,r["output"])
                q._write(record,{"outcome":outcome})
            outcome=json.loads(record.read_text())["outcome"]
            if outcome=="compile failed" and attempt==1:
                continue
            status=f"actual={MODEL}, think_sent=low; "+outcome
        reply=api(API+"/119/comments",name+" "+status)
        (root/"reported").write_text(str(reply["id"]))
        return True

def start_board(q,cfg):
    def poll():
        while True:
            try:
                if tick(q):
                    return
            except Exception as exc:
                logging.warning("UB09 sync: %s",type(exc).__name__)
            time.sleep(30)
    threading.Thread(target=poll,daemon=True,name="UB09").start()

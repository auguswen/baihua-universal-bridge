import argparse, json
from pathlib import Path
from .queue import FileQueue
from .schema import new_task
from .worker import Worker

def main(argv=None):
    ap=argparse.ArgumentParser(prog="bridge",description="百花通用橋接（模型無關）")
    ap.add_argument("--data",default="bridge-data"); ap.add_argument("--config",default="config.json")
    sub=ap.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("submit"); s.add_argument("--from",dest="sender",required=True); s.add_argument("--to",required=True)
    s.add_argument("--model",required=True); s.add_argument("--adapter",default="mock"); s.add_argument("--task",required=True)
    s.add_argument("--accept",action="append",required=True)
    w=sub.add_parser("worker"); w.add_argument("--once",action="store_true")
    st=sub.add_parser("status"); st.add_argument("task_id")
    a=ap.parse_args(argv); q=FileQueue(a.data)
    cfg=json.loads(Path(a.config).read_text(encoding="utf-8")) if Path(a.config).exists() else {}
    if a.cmd=="submit":
        t=new_task(a.sender,a.to,a.model,a.task,a.accept,adapter=a.adapter); q.submit(t); print(json.dumps(t,ensure_ascii=False))
    elif a.cmd=="worker":
        wk=Worker(q,cfg)
        if a.once: print(json.dumps(wk.run_once(),ensure_ascii=False))
        else: wk.run_forever()
    elif a.cmd=="status": print(json.dumps(q.status(a.task_id),ensure_ascii=False))
if __name__=="__main__": main()

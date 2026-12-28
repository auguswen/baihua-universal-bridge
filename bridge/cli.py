import argparse, json, sys
from pathlib import Path
from .queue import FileQueue
from .schema import new_task
from .worker import Worker

def default_worker_args(argv=None, base_dir=None, platform=None):
    """無參數（雙擊 exe）預設啟動常駐 worker，不再 exit 2 閃退。
    Windows 部署預設：資料 E:\\AI_Data\\BridgeData、設定 exe 旁 config.json。"""
    if argv:
        return list(argv)
    platform = platform or sys.platform
    base = Path(base_dir) if base_dir else Path(sys.executable).resolve().parent
    config = base / "config.json"
    data = r"E:\AI_Data\BridgeData" if platform.startswith("win") else "bridge-data"
    return ["--data", data, "--config", str(config), "worker"]

DEFAULT_CONFIG={
  "allowed_senders":["xiaomi","gpt","wen"],
  "allowed_models":["gpt-oss:20b","qwen3.5:9b","mock-model"],
  "allowed_cli_commands":["codex"],"lease_seconds":600,
  "adapters":{"mock":{"output":"mock-ok","tool_calls":1},
    "ollama":{"base_url":"http://127.0.0.1:11434"},
    "openai_compat":{"base_url":"http://127.0.0.1:11434/v1","api_key_env":"BRIDGE_API_KEY"},
    "cli":{"command":["codex","exec","-"],"actual_model":"gpt-oss:20b"}}}

def load_config(path):
    """缺設定不跳過白名單：自動建立含白名單的預設 config.json；壞設定/空白名單 fail-closed。"""
    p=Path(path)
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(DEFAULT_CONFIG,ensure_ascii=False,indent=2),encoding="utf-8")
        print(f"config created with allowlists: {p}",flush=True)
    try: cfg=json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: raise SystemExit(f"config invalid, refusing to start without allowlists: {p}: {e}")
    if not cfg.get("allowed_senders") or not cfg.get("allowed_models"):
        raise SystemExit(f"config missing allowed_senders/allowed_models, refusing to start (fail-closed): {p}")
    return cfg

def main(argv=None):
    argv = default_worker_args(sys.argv[1:] if argv is None else argv)
    ap=argparse.ArgumentParser(prog="bridge",description="百花通用橋接（模型無關）")
    ap.add_argument("--data",default="bridge-data"); ap.add_argument("--config",default="config.json")
    sub=ap.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("submit"); s.add_argument("--from",dest="sender",required=True); s.add_argument("--to",required=True)
    s.add_argument("--model",required=True); s.add_argument("--adapter",default="mock"); s.add_argument("--task",required=True)
    s.add_argument("--think", choices=["low"])
    s.add_argument("--accept",action="append",required=True)
    w=sub.add_parser("worker"); w.add_argument("--once",action="store_true")
    st=sub.add_parser("status"); st.add_argument("task_id")
    a=ap.parse_args(argv); q=FileQueue(a.data)
    cfg=load_config(a.config)
    if a.cmd=="submit":
        t=new_task(a.sender,a.to,a.model,a.task,a.accept,adapter=a.adapter)
        if a.think:
            if (a.adapter,a.model)!=("ollama","gpt-oss:20b"):
                ap.error("--think low requires --adapter ollama --model gpt-oss:20b")
            t["think"]=a.think
        q.submit(t); print(json.dumps(t,ensure_ascii=False))
    elif a.cmd=="worker":
        wk=Worker(q,cfg)
        if a.once: print(json.dumps(wk.run_once(),ensure_ascii=False))
        else:
            print(f"baihua-bridge worker started data={a.data} config={a.config}",flush=True)
            if cfg.get("ub09_enabled") is True:
                from .ub09 import start_board
                start_board(q,cfg)
            wk.run_forever()
    elif a.cmd=="status": print(json.dumps(q.status(a.task_id),ensure_ascii=False))
if __name__=="__main__": main()

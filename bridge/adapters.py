"""模型 adapter：新增模型只需實作 run()，不改核心。
每個 adapter 必須回報 actual_model；與 requested 不一致由 worker 立即報錯停止。
密鑰只從環境變數讀，永不寫入任務/log/repo。"""
from __future__ import annotations
import json, os, subprocess, urllib.request

class AdapterResult:
    def __init__(self,actual_model,output="",tool_calls=0,evidence=None):
        self.actual_model=actual_model; self.output=output
        self.tool_calls=tool_calls; self.evidence=evidence or {}

class MockAdapter:
    """明說是 mock：只供測試/驗收流程，不代表真模型。"""
    name="mock"
    def __init__(self,actual_model=None,output="mock-ok",tool_calls=1):
        # 預設身分固定 mock-model，禁止以 requested_model 代填冒充真模型（UB-20261228-02 P0）
        self._actual=actual_model if actual_model is not None else "mock-model"
        self._output=output; self._tc=tool_calls
    def run(self,task):
        return AdapterResult(self._actual,self._output,self._tc,
            {"mock":True,"identity_source":"mock_simulated"})

class OllamaAdapter:
    name="ollama"
    def __init__(self,base_url="http://127.0.0.1:11434"):
        self.base_url=base_url.rstrip("/")
    def run(self,task):
        payload={"model":task["requested_model"],"stream":False,
            "messages":[{"role":"user","content":task["task"]}],
            "options":{}}
        evidence={"adapter":"ollama"}
        if "think" in task:
            if task["requested_model"]!="gpt-oss:20b" or task["think"]!="low":
                raise ValueError("unsupported think/model")
            payload["think"]=evidence["think_sent"]="low"
        body=json.dumps(payload).encode()
        req=urllib.request.Request(self.base_url+"/api/chat",data=body,
            headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=task.get("timeout_seconds",300)) as r:
            data=json.loads(r.read())
        msg=data.get("message") or {}
        # 缺 model = 身分未知，禁止以 requested 代填（GPT 2026-12-28 驗收缺陷）
        return AdapterResult(data.get("model") or None,
            msg.get("content",""),len(msg.get("tool_calls") or []),evidence)

class OpenAICompatAdapter:
    """OpenAI-compatible HTTP（雲端或本機皆可）。api_key_env 只填環境變數名稱。"""
    name="openai_compat"
    def __init__(self,base_url,api_key_env="BRIDGE_API_KEY"):
        self.base_url=base_url.rstrip("/"); self.api_key_env=api_key_env
    def run(self,task):
        headers={"Content-Type":"application/json"}
        key=os.environ.get(self.api_key_env)
        if key: headers["Authorization"]="Bearer "+key
        body=json.dumps({"model":task["requested_model"],
            "messages":[{"role":"user","content":task["task"]}]}).encode()
        req=urllib.request.Request(self.base_url+"/chat/completions",data=body,headers=headers)
        with urllib.request.urlopen(req,timeout=task.get("timeout_seconds",300)) as r:
            data=json.loads(r.read())
        msg=((data.get("choices") or [{}])[0].get("message") or {})
        return AdapterResult(data.get("model") or None,
            msg.get("content") or "",len(msg.get("tool_calls") or []),{"adapter":"openai_compat"})

class CliAdapter:
    """CLI agent（如 codex）。command 必須在 allowlist；actual_model 由設定宣告，
    與 requested 不一致時 worker 在執行前就報錯，不默默換模型。"""
    name="cli"
    def __init__(self,command,actual_model,allowed_commands):
        if command[0] not in allowed_commands: raise ValueError("cli not in allowlist")
        self.command=command; self.actual_model=actual_model
    def run(self,task):
        if self.actual_model!=task["requested_model"]:
            return AdapterResult(self.actual_model,"",0,{"adapter":"cli","preflight":"model_mismatch"})
        p=subprocess.run(self.command,input=task["task"],capture_output=True,text=True,
            timeout=task.get("timeout_seconds",300))
        # 純文字輸出不是工具呼叫；只計結構化事件（JSON line: type=tool_call/function_call 或 tool_calls 陣列）
        tc=0
        for line in p.stdout.splitlines():
            try: obj=json.loads(line)
            except Exception: continue
            if isinstance(obj,dict):
                if obj.get("type") in ("tool_call","function_call"): tc+=1
                elif isinstance(obj.get("tool_calls"),list): tc+=len(obj["tool_calls"])
        return AdapterResult(self.actual_model,p.stdout.strip(),tc,
            {"adapter":"cli","returncode":p.returncode,"stderr":(p.stderr or "").strip()[-2000:],
             "tool_call_source":"structured_events_only","identity_source":"config_declared"})

def build_adapter(cfg,task):
    kind=task.get("adapter","mock"); a=(cfg.get("adapters") or {}).get(kind) or {}
    if kind=="mock": return MockAdapter(a.get("actual_model"),a.get("output","mock-ok"),a.get("tool_calls",1))
    if kind=="ollama": return OllamaAdapter(a.get("base_url","http://127.0.0.1:11434"))
    if kind=="openai_compat": return OpenAICompatAdapter(a["base_url"],a.get("api_key_env","BRIDGE_API_KEY"))
    if kind=="cli": return CliAdapter(a["command"],a["actual_model"],cfg.get("allowed_cli_commands") or [])
    raise ValueError(f"unknown adapter {kind}")

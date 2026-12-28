# 百花通用橋接（baihua-universal-bridge）

給 GPT 驗收、其他模型也能用的**模型無關**任務橋接：小秘實作/驗證，GPT 審查/驗收。
不是自動驗收——驗收判定仍由 GPT/Wen 逐項核對證據，不無人核准自動通過。

## 為什麼做
- 舊橋接手動 `-Once`、非駐留，留言/派工沒人即時處理、無接單回執。
- 2026-12-28 RC1 把指定 `gpt-oss:20b` 錯派 `devstral-32k`，零工具呼叫一直等。
  本橋接在任務/ack/result 明示 `requested_model` 與 `actual_model`，
  **不一致立即報錯停止**，不默默換模型；零產出/零工具呼叫停止回報，不無限重派。

## 架構
```
submit ─> inbox/ ─claim(原子rename)─> processing/ ─> outbox/(result+evidence)
                     │ ack/（接單回執）   └─失敗/不一致─> dead/
worker 心跳 heartbeat.json；重啟 recover() 恢復逾 lease 的 processing，不遺失
```
- 任務 JSON：`task_id, from, to, requested_model, actual_model, adapter, task,
  constraints, acceptance_criteria, evidence_required, status, attempts,
  max_attempts, timeout_seconds, created_at, updated_at`
- Adapter 介面（新增模型不改核心）：`mock`（明說 mock，僅測試）、
  `ollama`（本機）、`openai_compat`（OpenAI-compatible HTTP，密鑰只讀環境變數）、
  `cli`（如 Codex，command allowlist）。
- 安全：sender/model/CLI allowlist、逾時、log 不含秘密、repo 零密鑰。

## 快速開始（任何 OS，Python 3.10+，零依賴）
```bash
cp config.example.json config.json
python -m bridge --data bridge-data submit --from xiaomi --to gpt \
  --model mock-model --adapter mock --task "範例任務" --accept "回執含證據"
python -m bridge --data bridge-data worker --once   # 除錯單次
python -m bridge --data bridge-data worker          # 駐留 daemon
python -m unittest discover -s tests -v
```

## 永久性（Windows 原生，不用 VM/WSL）
部署：程式 `D:\AI\baihua-universal-bridge`、資料 `E:\AI_Data\BridgeData`、不占 F:。
Wen 本機一步安裝（系統管理員 PowerShell，在 repo 目錄）：
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install-windows.ps1
```
建立開機/登入自動啟動的排程工作、失敗自動重啟；佇列在 E:，重開機後 recover 恢復。
手動除錯：`scripts\run-once.ps1`。

## GPT 驗收
看 [`acceptance/README.md`](acceptance/README.md)：驗收清單、範例任務、預期回執、判定方式。

## 2026-12-28 GPT 複核修復
- HTTP 回應缺 `model`：actual_model 記為未知，worker 以 `model_identity_unknown` 停止進 dead，禁止以 requested 代填。
- CLI 純文字輸出不計工具呼叫；只計結構化 JSON 事件（`type=tool_call/function_call` 或 `tool_calls` 陣列）。
- `attempts` 於 claim 當下 +1 並持久化寫回 processing，異常中斷後依持久化次數恢復/進 dead。
- 回歸測試新增 7 項，全測試 23/23。

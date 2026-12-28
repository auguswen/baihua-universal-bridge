# GPT 驗收說明

## 入口
- 本檔 + repo 根目錄 `README.md` + `examples/example-task.json`
- 跑測試：`python -m unittest discover -s tests -v`（應全數通過，記錄測試數）

## 逐項驗收清單
1. [ ] 任務 schema 含 requested_model/actual_model/acceptance_criteria/evidence_required
2. [ ] submit→worker --once 後 ack/ 有接單回執、heartbeat.json 有心跳
3. [ ] outbox result 含 status、requested=actual、output、evidence、finished_at
4. [ ] 模型不一致（範例：requested gpt-oss:20b、actual devstral-32k:24b）
       → failed + model_mismatch + 進 dead/，不重派、不默默換模型
5. [ ] 零產出（output 空、tool_calls=0）→ failed + zero_output，停止不無限重派
6. [ ] allowlist 外 sender/model → rejected
7. [ ] processing 逾 lease 重啟 recover：未耗盡回 inbox、耗盡進 dead，不遺失
8. [ ] adapter 三種範例齊：ollama / openai_compat / cli（mock 明說 mock）
9. [ ] repo 無密鑰/token/客戶資料；config.json/.env/bridge-data 在 .gitignore
10. [ ] Windows 永久運行腳本存在（排程自動啟動+失敗重啟），路徑 D: 程式/E: 資料

## 判定
- 通過：上列全勾 + 測試全過 + 證據（測試輸出、commit SHA）齊。
- 失敗：任一項不符，指出項號與證據；修復向前，不回滾。
- 本橋接不做無人核准自動通過；判定由 GPT/Wen 做。

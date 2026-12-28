# 統一開發平台（AI Agent Studio V2）驗收清單 — 2026-12-23 版

取代 2026-12-17 版狀態。Wen 2026-12-23 明示不需逐步同意，ctx64k 對照測試亦同意（「那項一樣」）。
主分支／正式版未動、未 push、正式發布未做。
整體進度：約 90%（P0、PR #134 隔離挑選、隔離 GUI 驗收、installer 候選週期、ctx64k 對照皆完成；剩 Wen 本機 push、正式 profile／正式安裝升級、正式發布決策）。

## 盤點（2026-12-23 06:47 CST，桌機實測）

- [x] 主 worktree `E:\AI_Data\Projects\FloralV2-Work`：分支 `studio-v2/localdev-gui-merge`、HEAD `2c0c0d194d6d663a833df41be7bea4a8a376f6ac`，與紀錄一致；未追蹤檔（shuihu-* 候選、local-dev-output 等）未動
- [x] 正式安裝 `D:\AI\BaihuaStudio` 仍為 2.0.4 兩版目錄，未動
- 證據：桌機 `local-dev-output\round11-verify-20261223\`（pre-branch.txt／pre-status.txt）

## PR #134 隔離挑選（候選分支）

- 桌機 `git fetch origin codex/v2-runtime-recovery` 失敗（wincredman 無法持久化憑證、terminal prompts disabled），改以 GitHub connector 讀 PR #134（HEAD `1a45640d53331f1b265a4fe581ac5532ebbd294a`）檔案內容手動移植，移植檔 SHA256 與下載內容逐一核對一致
- 候選分支：`studio-v2/candidate-20261223-pr134-picks`（worktree `E:\AI_Data\Projects\FloralV2-Candidate-20261223`），基底 `2c0c0d1`
- [x] 只移植：`studio-v2/native/studio_task.hpp`、`test_studio_task.cpp`、native CMakeLists 合約清單加入 `studio_task`、`studio-v2/scripts/Test-InstallerManifest.ps1`，及其相依檢查器 `Test-WindowsInstaller.ps1`（manifest 測試無法單獨執行，故一併移植；未移植 Build-WindowsInstaller／NSIS 線，本機 installer 為 setup.cpp 線）
- [x] 未移植／未盲合：main.rs、workspace_gui.rs、source_development.rs、studio.cpp、Studio.nsi、evidence 等其餘 32 檔
- [x] Windows 驗證：native CTest 14/14（含新增 native_studio_task）、UI CTest 1/1（workspace_layout）、Rust 35/35＋lifecycle 3/3、installer manifest 測試 1 正向＋7 拒絕案例全過
- [x] commit（未 push）：`5e11c6af8990f79b9f2e8a72db6cdd200780bafd`「Candidate: isolate PR134 studio_task and installer manifest check」（5 檔，+336/-1）
- 回滾：`git worktree remove E:\AI_Data\Projects\FloralV2-Candidate-20261223` 後刪候選分支；主 worktree 不受影響

## GUI 驗收（隔離 profile，非正式 profile）

差異明示：用全新隔離 storage profile（證據目錄 gui-accept\，9 role 目錄＋獨立 DB），未碰正式 profile／DB；正式 profile 開啟仍待 Wen 在場確認。GUI 為候選分支建置（標題「百花 AI 工作室 2.0.5」），經互動桌面工作階段啟動截圖、親眼核對。

- [x] 青花瓷背景：porcelain.bmp 隨 exe 載入，截圖可見青花紋樣邊框與卡片
- [x] 專案掃描分組：全硬碟掃描完成，52 個專案／81 個位置分組顯示（snowflowerai工作室 9 位置、AIEngineeringCAD 3 位置等），已查 7849 目錄、深度限制略過 3891 子目錄；進度顯示「已完成 100%」
- [x] 進度／Token 顯示：GUI 有進度與 token 用量欄；導師實測（qwen3:8b）回覆 GUI_ACCEPT_OK，token 入 106／出 4，累計同步；截圖當下對話欄顯示「本次對話尚無 token 用量」（導師測試走 gui-session，未選專案對話）
- [x] 真實派工一輪（小任務）：hello.cpp 派工 devstral-32k:24b，第 2 次嘗試成功，3 個工作區工具事件，gpt-oss:20b 獨立審查 accept，486.7 秒，token 入 97714／出 542；候選 hello.exe 實跑輸出 HELLO_ACCEPT_20261223、exit 0；沙盒建置驗證仍 not_run（沿用已知限制）
- 截圖：`~/workspace/goals/ai-agent-studio/hidden_files/2026-12-23-verify/gui-window.png`；桌機證據 gui-accept\（gui-session-output.txt、dispatch-transcript.txt、gui-shot-log.txt）
- 觀察：隔離 profile 註冊的 Acceptance Probe 專案未出現在截圖專案樹（樹上為偵測到的專案）；註冊專案顯示待正式 profile 再確認

## Installer 重建（候選，不覆寫正式版）

- [x] 候選版號 2.0.5（對齊 GUI 標題；正式版仍 2.0.4）；payload 8 檔（gui／host／worker／native.dll／probe／SKILL.md／broker／porcelain.bmp）雜湊清單 payload.sha256
- [x] `BaihuaStudioSetup-2.0.5-candidate.exe` 5,510,144 bytes，SHA256 `1dd8218ebbcc8aa3f8a8a2f5673e151e84644452859dd00c1eb388218e11ebb8`；source-commit.txt = 候選 commit
- [x] 隔離目錄實測：/install exit 0、payload 雜湊 8/8 相符、再次 /install（升級路徑）exit 0、/rollback exit 0（active/previous 對調）、/uninstall exit 0 且目錄全清
- 位置：桌機 `local-dev-output\round11-verify-20261223\installer-candidate\`（setup、SHA256SUMS.txt、payload.sha256、source-commit.txt）；紀錄 installer-cycle.log
- 回滾：候選未裝入正式目錄；刪 installer-candidate 目錄即回復

## ctx64k 對照測試（Wen 2026-12-23 明示同意）

- 影響／回滾紀錄：證據目錄 ctx64k-consent.txt。衍生模型共用權重 blob、無下載，`OLLAMA_MODELS=E:\AI_Data\AI_Models\LLM`、不占 F:；回滾 `ollama rm qwen3:8b-ctx64k`／`ollama rm gpt-oss:20b-ctx64k`（目前保留供 Codex 路線使用）
- [x] 建立 `qwen3:8b-ctx64k`、`gpt-oss:20b-ctx64k`（僅 PARAMETER num_ctx 65536，Capabilities 含 tools）。注意 qwen3 架構 context length 40960，65536 超出原生上限、實際可能被封頂；gpt-oss 原生 131072，64k 有效
- [x] 工具呼叫發射對照（同一 write_file 工具、同 prompt、temperature 0）：
  - chat 端點：qwen3:8b-ctx32k 5/5、qwen3:8b-ctx64k 5/5 皆回結構化 tool_calls
  - responses 端點：qwen3:8b-ctx64k 3/3、gpt-oss:20b-ctx64k 3/3、devstral-32k:24b 3/3 皆回 function_call
- 判讀（誠實）：小 prompt 直打 API 時 ctx32k 也可靠發射，與 Codex 派工實測（qwen3:8b-ctx32k 約 1/4、devstral-32k 3/3）不同；ctx 大小不是 API 層發射的根因，差異在 Codex 長 prompt／工具集複雜度與模型本身。不得宣稱 ctx64k 已解決 Codex 工具呼叫；派工預設維持 devstral-32k:24b
- 證據：ctx64k-results.json

## Push 前衝突處理（2026-12-23 08:14 CST）

- Wen 本機 pull --rebase 遇 add/add 衝突：遠端 `9a199cf` 為本機 `e874342` 的 snapshot 快照，`-w` 差異只剩 `porcelain.bmp` 被省略、其餘 9 檔為 CRLF/LF 行尾差，無實質新內容
- 備份分支 `backup/localdev-pre-merge-20261223`（= `2c0c0d1`）；`git merge -s ours 9a199cf`，merge commit `e14b2a63ca51b6622de45da028ab889a6fa1304e`，tree 與已驗證版相同（diff 空）；未 force、未動 main
- 驗證：Rust 35/35＋lifecycle 3/3、native CTest 13/13；證據桌機 `local-dev-output\round12-merge-20261223\`
- 回滾（push 前）：`git reset --hard backup/localdev-pre-merge-20261223`
- 2026-12-23 08:23 CST 查 GitHub：遠端 `studio-v2/localdev-gui-merge` 仍為 `9a199cf`、候選分支尚不存在，push 尚未完成

## 剩餘項

1. [ ] Wen 本機 push：`studio-v2/localdev-gui-merge`（HEAD `e14b2a6`，含 `porcelain.bmp`）與 `studio-v2/candidate-20261223-pr134-picks`（`5e11c6a`）（SSH 無 GitHub 憑證，只能本機推）；推完核對遠端 HEAD
2. [ ] 候選分支併入 `studio-v2/localdev-gui-merge` 的決策（目前僅候選分支 commit）
3. [ ] 正式 GUI 驗收：正式 profile 開啟、註冊專案顯示、真實派工一輪（Wen 在場）
4. [ ] 正式安裝升級：2.0.5 候選裝入 `D:\AI\BaihuaStudio`（Wen 點頭才裝；隔離週期已驗）
5. [ ] 正式發布決策（Wen 點頭才發）

## 已知限制（沿用，未解）

- 開發迴圈裁決只看編譯＋測試，近乎 no-op 的候選仍可能通過
- 獨立審查固定 gpt-oss:20b
- 沙盒建置驗證 not_run
- Test-WindowsInstaller.ps1 的 InstallAndUninstall 路徑為 PR 的 NSIS 候選格式，本機 setup.cpp 候選不適用；本輪以其唯讀 manifest 檢查＋setup.cpp 隔離週期驗證

## 候選併入＋正式安裝 2.0.5（2026-12-23 08:28 CST，Wen 核准）

- [x] 備份分支 `backup/pre-candidate-merge-20261223`（= `e14b2a6`）；候選 `5e11c6a` 併入 `studio-v2/localdev-gui-merge`，merge commit `724427bdc575a8520d7935d6f65f825db634b78d`，無衝突，main 未動
- [x] 併入後驗證：native CTest 14/14（含 native_studio_task）、Rust 35/35、lifecycle 3/3（`FLORAL_TEST_WORKER` 指向新 build worker）；證據桌機 `local-dev-output\round13-candidate-merge-20261223\`
- [x] 正式目錄備份：`D:\AI\BaihuaStudio-backup-2.0.4-20261223`（完整複製 2.0.4 兩版目錄）
- [x] 2.0.5 候選 installer（SHA256 `1dd8218e…ebb8` 與紀錄一致）`/install D:\AI\BaihuaStudio` exit 0；releases.txt active=`2.0.5-134424594126773811-36452`、previous=2.0.4；payload 雜湊 8/8 相符
- [x] 啟動驗證：`BaihuaStudio.exe` exit 0 並拉起 `2.0.5-…\floral_studio_gui.exe`（SSH 工作階段無互動桌面，視窗標題未擷取；同 payload 隔離驗收標題為「百花 AI 工作室 2.0.5」）。正式 profile 視窗確認待 Wen 開啟
- 回滾：installer `/rollback D:\AI\BaihuaStudio` 切回 2.0.4，或還原備份目錄；git 回滾 `git reset --hard backup/pre-candidate-merge-20261223`（push 前）
- [ ] Wen 本機 push 併入 commit：`git push origin studio-v2/localdev-gui-merge`

## 專案樹收納＋分支自動合併＋個案規範併入正式版 2.0.6（2026-12-23，Wen 核准）

- [x] 候選 `studio-v2/candidate-20261223-tree-hide`（8fe5821）併入 `studio-v2/localdev-gui-merge`，merge commit `5fe3b29`，備份分支 `backup/pre-tree-hide-merge-20261223`（=724427b）；版號 2.0.6 commit `9fc6299b39c1d7894c0108ff630bc5e0e5dbb71f`
- [x] 驗證：native CTest 14/14、UI CTest 1/1、Rust 38/38＋lifecycle 3/3；installer `BaihuaStudioSetup-2.0.6.exe` SHA256 `36045ae11ede0f06b49b630072117a198171e0fb78d021317789b82a15d2aabd`
- [x] 正式目錄備份 `D:\AI\BaihuaStudio-backup-2.0.5-20261223`；裝入 `D:\AI\BaihuaStudio` active=`2.0.6-134424616776885937-34244`，payload 8/8，啟動截圖標題「百花 AI 工作室 2.0.6」

## 目前開發案子完整列出＋去重＋計算機移除，正式版 2.0.7（2026-12-23，Wen 截圖糾正）

- 問題：2.0.6 專案樹只有 MicroWeather、MikanWeather 兩條分支重複、計算機；其他開發中案子未出現
- [x] 候選 `studio-v2/candidate-20261223-current-projects`（d2d6fb5）：同專案多位置/分支以 git identity 去重只留主線一案；開發中案子清單（統一開發平台、百花幻境創作工作室、小黃鴨加密幣、微型天氣系統、AICAD系統、橘日天氣、comfy工作室、荒野起點、水泊人家、水滸傳・天導108星）掃描到未註冊者自動原地註冊列出；計算機測試案封存移除（證據保留在狀態庫/日誌，未刪）
- [x] 預覽截圖親眼確認 10 案、MikanWeather 只一條、無計算機；host ui-projects 回應 P 列 10 案
- [x] 併入 `studio-v2/localdev-gui-merge` merge commit `c60d105`，備份分支 `backup/pre-current-projects-merge-20261223`；版號 2.0.7 commit `55cf165b8d270fde5eb090f0a79c5926136dddde`；main 未動
- [x] 驗證：native CTest 14/14、UI CTest 1/1、Rust 39/39＋lifecycle 3/3；installer `BaihuaStudioSetup-2.0.7.exe` 5,601,280 bytes SHA256 `21c48c8ada2241bc1425f3fa5919b7e6a746bbac82fb8b5d332e35a6c1096295`
- [x] 正式目錄備份 `D:\AI\BaihuaStudio-backup-2.0.6-20261223`；裝入 active=`2.0.7-134424636229657839-38324`，payload 8/8；正式版啟動截圖「百花 AI 工作室 2.0.7」「目前開發的案子（10）」親眼確認
- 證據：桌機 `local-dev-output\round15-current-projects-20261223\`；截圖 `~/workspace/goals/ai-agent-studio/hidden_files/2026-12-23-tree-hide-merge/gui-formal-207.png`
- 待 Wen 本機 push：`git push origin studio-v2/localdev-gui-merge`（含 5fe3b29、9fc6299、c60d105、55cf165）

## 加入專案自動掃描勾選併入正式版 2.0.8（2026-12-23 18:40 CST，Wen 核准）

- [x] 併入前盤點：主 worktree `E:\AI_Data\Projects\FloralV2-Work` 分支 `studio-v2/localdev-gui-merge` HEAD `55cf165b8d270fde5eb090f0a79c5926136dddde`（2.0.7），追蹤檔乾淨、未追蹤檔未動；候選 `studio-v2/candidate-20261223-add-project-auto`（`fbc094c78ca3fe6a16f6fd94bd5ba1742eb78b32`）基底即 HEAD，只改 `studio-v2/ui/workspace.cpp`（+179/-35）；正式版 active 2.0.7
- [x] 備份分支 `backup/pre-add-project-auto-merge-20261223`（= `55cf165`）；候選併入 merge commit `bb5228dc2f972df6e8dca1d9526e5ad3fc65859d`，無衝突，main 未動、未 force
- [x] 版號 2.0.8 commit `b4a86a12a93d68a07e55eda0e427af44d4b7487b`（沿用慣例改 `studio-v2/host/src/codex_dispatch.rs` 與 `studio-v2/ui/workspace.cpp` 兩處）
- [x] 驗證：native CTest 14/14、UI CTest 1/1（workspace_layout）、Rust 39/39＋lifecycle 3/3（`FLORAL_TEST_WORKER` 指向新 build worker）、installer manifest 測試 1 正向＋7 拒絕全過
- [x] installer `BaihuaStudioSetup-2.0.8.exe` 5,621,760 bytes，SHA256 `4043745f368861efb45a690e0ce1a33398ff82ea62680e80b39baacb0d3cf984`；payload 8 檔雜湊清單 payload.sha256、source-commit.txt = 版號 commit
- [x] 正式目錄備份 `D:\AI\BaihuaStudio-backup-2.0.7-20261223`（完整複製，23 檔，releases.txt 2.0.7/2.0.6）；`/install D:\AI\BaihuaStudio` exit 0，active=`2.0.8-134424961640881108-20248`、previous=2.0.7，payload 雜湊 8/8 相符
- [x] 啟動驗證：SSH session 0 啟動正式版 GUI 程序成功但無互動桌面視窗（handle=0，截圖不可用）；改以互動桌面（session 1）排程工作啟動 `D:\AI\BaihuaStudio\BaihuaStudio.exe`，視窗標題「百花 AI 工作室 2.0.8」、專案樹「目前開發的案子（10）」清單與「加入專案」按鈕親眼確認，截圖後正常關閉、排程工作已移除
- 證據：桌機 `local-dev-output\round16-add-project-auto-20261223\`（各 log、installer\、gui-formal-208.png、gui-formal-shot-log.txt）；截圖 `~/workspace/goals/ai-agent-studio/hidden_files/2026-12-23-add-project-auto-merge/gui-formal-208.png`
- 回滾：installer `/rollback D:\AI\BaihuaStudio` 切回 2.0.7，或還原備份目錄 `D:\AI\BaihuaStudio-backup-2.0.7-20261223`；git 回滾（push 前）`git reset --hard backup/pre-add-project-auto-merge-20261223`
- [ ] 未驗證：正式 profile 按「加入專案」自動掃描勾選註冊實測（本輪未在正式 profile 點按，避免改動正式註冊清單；候選階段已驗 UI 編譯、UI CTest 與預覽截圖）
- [ ] Wen 本機 push：`cd E:\AI_Data\Projects\FloralV2-Work` 後 `git push origin studio-v2/localdev-gui-merge`（含 merge `bb5228d` 與版號 `b4a86a1`；SSH wincredman 無法 push）

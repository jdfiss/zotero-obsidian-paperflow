# paperflow：Zotero → Claude Code → Obsidian 論文閱讀流程

**在 Zotero 把論文標成「已讀」，Obsidian 就會出現一份深度筆記，裡面有你自己畫的重點，旁邊還有一份翻好的中文 PDF。每天自動從 arXiv 和 Hugging Face Daily Papers 找新論文放進 Zotero，依你的收藏排序。** 用你的 Claude Code 登入就能跑，不用另外申請 LLM 金鑰，不用架伺服器，不用設排程。

[English README](README.md) · 給 AI agent 看的：[AGENTS.md](AGENTS.md)

```mermaid
flowchart LR
  A[arXiv<br/>HF Daily Papers] -->|discover 每天一次| B[(Zotero<br/>待看＋自動)]
  B -->|你讀、畫重點<br/>標「已讀」| C{sync}
  C -->|claude -p + DeepPaperNote| D[深度筆記<br/>公式、圖、分析]
  C -->|claude -p| E[我畫的重點＋<br/>跟我的方向有什麼關係]
  C -->|pdf2zh-next 選用| F[中文 PDF]
  D & E & F --> G[(Obsidian)]
  C -.選用.-> H[Telegram 通知]
```

## 流程

1. **找論文**：每個主題每天最多加幾篇進對應的 Zotero 資料夾，標「待看」「自動」。庫裡有 5 篇以上你真的留下的論文後，改用相似度排序（fastembed）。
2. **讀**：在 Zotero 讀、畫重點。四個狀態標籤上色後，按 1–4 就能切換。
3. **寫筆記**：標「已讀」後，DeepPaperNote 寫主體（方法、公式、嵌圖、評析）。
4. **個人化**：補上「我畫的重點」（Zotero 標註依主題整理、標頁碼）和「跟我的方向有什麼關係」（依 `research_interests`）。
5. **翻譯**：pdf2zh-next 整篇翻譯，保留排版和公式，筆記開頭附連結。
6. **通知**：有事才傳一則 Telegram。

## 中文使用者的設定

`paperflow.toml`：

```toml
[zotero]
tag_to_read = "待看"
tag_read = "已讀"
tag_auto = "自動"
keep_tags = ["在讀", "已讀", "重要"]

[notes]
language = "zh-TW"
reader_profile = "一位研究所學生"
research_interests = "LLM agent、大型語言模型的強化學習、推理"
convert_zh_cn_to_zh_tw = true      # DeepPaperNote 用 zh-CN 輸出，再轉台灣繁體（OpenCC s2twp，引號改「」）

[translate]
enabled = true
engine = "bing"                    # 免金鑰；Google 免費端點常被 429 擋
lang_out = "zh-TW"
```

`~/.deeppapernote/config.json` 的 `obsidian_vault` 加上 `papers_dir`，要等於 `notes_dir`，`output_language` 設 `zh-CN`。

安裝和指令同英文版：`pip install -e ".[all]"` → `paperflow init` → 改設定 → `paperflow doctor` → `paperflow run`。Windows 可以把 `scripts/paperflow-windows.bat` 放桌面，雙擊就會開 Zotero 並在背景跑完整流程。

## 已知限制

- Bing 會把模型名硬翻（例如 Gemini 變成「雙子座」）。詞表只有 LLM 引擎支援。
- Claude Code 登出時，sync 會停下來提醒你執行 `claude auth login`，不會退而寫較差的筆記。
- 一篇論文 DeepPaperNote 約 10–20 分鐘，翻譯 30 頁約 8 分鐘。

授權：MIT。DeepPaperNote（MIT）、pdf2zh-next（AGPL-3.0，只當外部程式呼叫）、zotero-mcp（MIT）都沒有包在這個 repo 裡。詳見 [THIRD_PARTY.md](THIRD_PARTY.md)。

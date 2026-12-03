# paperflow：存一篇論文，3 分鐘開始讀，筆記自動傳到手機

**在瀏覽器按一下 Zotero Connector、存進「To read」資料夾，3 分鐘後前幾頁的中英對照就自動打開；再過幾分鐘，完整的
中英對照 PDF 掛回 Zotero，Obsidian 裡多一篇深度筆記（含你畫的重點、跟你研究方向的關係、跟你論文庫裡哪幾篇有關），
同時轉成 PDF 傳到 Telegram。** 想要一步一步的白話教學，按一個按鈕就多寫一份教學筆記。每天還會從 arXiv 和
Hugging Face Daily Papers 挑新論文放進 Zotero，每篇附一句話介紹。

用你已登入的 Claude Code 執行：不需要另外的 LLM API 金鑰、不用伺服器、不用排程。

[English README](README.md) · [更新紀錄](CHANGELOG.md)

![存進 Zotero 約 3 分鐘後：左原文、右中文的前幾頁](docs/images/bilingual.png)

| 投遞視窗與通知 | 手機上的深度筆記 PDF |
|---|---|
| ![paperflow inbox](docs/images/inbox.png) | ![深度筆記 PDF，公式已排版](docs/images/note-pdf.png) |

## 實測一篇

20 頁的 arXiv 論文（EGBO），14:45:30 存進「To read」：

| 時間 | 發生什麼 |
|---|---|
| +2:36 | 前 3 頁中英對照自動打開，跳出「📖 開始讀」，可以按「也寫教學筆記」 |
| +6:26 | 完整中英對照掛進 Zotero 並在 Zotero 打開 |
| +10:53 | 深度筆記＋我畫的重點＋跟我研究的關係＋相關主題寫進 Obsidian，條目移出「To read」，筆記 PDF 傳到 Telegram |

Claude 用量（`paperflow usage`）：深度筆記 10 分鐘，換算 API 價約 US$4.4；個人段落約 US$0.4。用訂閱的話是吃額度，不扣錢。翻譯（Bing）、Telegram、轉 PDF 都免費。

## 有哪些功能

- **三種投遞方式**：瀏覽器 Connector 選「To read」／把 PDF 拖進 `paperflow inbox` 視窗或投遞資料夾／在 Zotero 把條目拖進「To read」
- **3 分鐘先讀**：先翻前 `preview_pages` 頁打開，剩下的接著翻（用快取，不重翻）
- **中英對照掛回 Zotero**：左原文右譯文，在 Zotero 閱讀器裡讀、畫重點
- **修好長段落被截斷**：pdf2zh-next 的免費 Bing 引擎會把超過 1000 字元的段落直接切掉（譯文後半段空白）。paperflow 修補本機安裝的 pdf2zh，長段落分段翻再接回去，並清掉被截斷的快取
- **深度筆記**：DeepPaperNote（方法、公式、圖表、批判）
- **你的重點、你的方向、相關主題**：Zotero 標註按主題整理；跟 `research_interests` 的關係；連到論文庫裡相關筆記的 `[[雙向連結]]`、#標籤、下一步可追的論文。同一次呼叫，幾乎不多花
- **教學筆記（按了才寫）**：知識點地圖、比喻、完整案例、把公式代數字算一遍、怎麼讀結果表、批判閱讀、自我檢查（答案收起來）。在「開始讀」的時候按，會跟深度筆記同時寫
- **手機上讀**：深度筆記、教學筆記轉成 PDF（KaTeX 排公式）傳到 Telegram
- **每日新論文**：依你的主題挑新論文、依你的收藏排序，每篇一句話介紹（寫進 Zotero 的 Extra 欄和 Telegram）
- **用量紀錄**：每次 Claude 呼叫都記下來，`paperflow usage` 看每個步驟花多少
- **安全重試**：額度用完或登出會停下來並說明原因，30 分鐘後再試，同一個錯誤不會一直傳 Telegram

## 安裝（約 10 分鐘）

```bash
git clone https://github.com/jdfiss/zotero-obsidian-paperflow
cd zotero-obsidian-paperflow
pip install -e ".[all]"
paperflow init                # 產生 ./paperflow.toml
```

1. 改 `paperflow.toml`：`paths.notes_dir`（Obsidian 裡放論文筆記的資料夾）、`notes.research_interests`、`notes.language = "zh-TW"`、`[[discover.topics]]`（每個主題對應一個 Zotero 資料夾）。中文使用者通常也設 `translate.enabled = true`、`lang_out = "zh-TW"`、`convert_zh_cn_to_zh_tw = true`。
2. Zotero 7+：設定 → 進階 → 勾「允許此電腦上的其他應用程式與 Zotero 通訊」；新增一個叫 **`To read`** 的資料夾（名稱可在 `zotero.read_collection` 改，例如「要讀」）。
3. `uv tool install zotero-mcp-server` → `zotero-mcp setup`，允許本機寫入（加論文、掛中英對照、移出 To read 用）。
4. 建議：裝 DeepPaperNote 外掛，`~/.deeppapernote/config.json` 寫到 `notes_dir`；`uv tool install --python 3.12 pdf2zh-next` 開翻譯。
5. Telegram（選用）：@BotFather 建 bot，設 `telegram.enabled = true` 和環境變數 `PAPERFLOW_TG_TOKEN`、`PAPERFLOW_TG_CHAT_ID`。
6. `paperflow doctor` 全部檢查一次，缺什麼會告訴你怎麼補。

## 每天怎麼用

```bash
paperflow inbox       # Windows 可用 pythonw -m paperflow inbox（不跳黑視窗）
```

視窗開著就好。要讀一篇論文，三選一：

- 瀏覽器：在 arXiv **摘要頁**（`/abs/…`，不是 `/pdf/`）按 Zotero Connector，在小視窗選 **To read**
- 桌面：把 PDF 拖進視窗（選「Read now」），或丟進 `~/Desktop/paperflow-inbox/read-now/`
- Zotero：把條目拖進 **To read**

只想存不想跑：視窗選「Just save」，或 Connector 存到別的資料夾。

## 指令

```bash
paperflow doctor / inbox / run
paperflow discover [--dry-run]
paperflow sync [--dry-run] [--redo 條目KEY]
paperflow teach 條目KEY          # 已有筆記的論文補寫教學筆記
paperflow usage                  # 每個步驟的 Claude 用量
paperflow patch-pdf2zh           # 手動套用 Bing 長段落修補
```

## 常見問題

| 狀況 | 怎麼辦 |
|---|---|
| Connector 顯示 Saving to… 但沒存進來 | 要在 arXiv 摘要頁按，不要在 `/pdf/` 頁；Zotero 要先開著 |
| 譯文長段落後面空白 | `paperflow patch-pdf2zh` 後 `sync --redo` |
| 標題被切成幾段翻（例如「計分 g … wi thheld」） | pdf2zh 依賴的 babeldoc 0.7 版面分析問題，等上游更新 |
| 額度用完 | 等額度恢復，視窗 30 分鐘後自動再試 |
| 存進 To read 沒反應 | `paperflow doctor`，資料夾名稱要和 `read_collection` 完全一樣 |

授權：MIT。呼叫但不包含 DeepPaperNote（MIT）、pdf2zh-next（AGPL-3.0，當獨立程式執行；修補只改你本機的安裝）、zotero-mcp（MIT）、Claude Code。詳見 [THIRD_PARTY.md](THIRD_PARTY.md)。

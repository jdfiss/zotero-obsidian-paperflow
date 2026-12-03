# paperflow：存一篇論文，3 分鐘開始讀，筆記自動傳到手機

**三行指令裝好。之後在瀏覽器按一下 Zotero Connector、存進「To read」資料夾，3 分鐘後前幾頁的中英對照就自動打開；再過幾分鐘，完整的
中英對照 PDF 掛回 Zotero，Obsidian 裡多一篇深度筆記（含你畫的重點、跟你研究方向的關係、跟你論文庫裡哪幾篇有關），
同時轉成 PDF 傳到 Telegram。** 想要一步一步的白話教學，按一個按鈕就多寫一份教學筆記。每天還會從 arXiv 和
Hugging Face Daily Papers 挑新論文放進 Zotero，每篇附一句話介紹。

用你已登入的 Claude Code 執行：不需要另外的 LLM API 金鑰、不用伺服器、不用排程。

[English README](README.md) · [更新紀錄](CHANGELOG.md)

![存進 Zotero 約 3 分鐘後：左原文、右中文的前幾頁](docs/images/bilingual.png)

| 投遞視窗與通知 | 手機上的深度筆記 PDF |
|---|---|
| ![paperflow inbox](docs/images/inbox.png) | ![深度筆記 PDF，公式已排版](docs/images/note-pdf.png) |

## 快速開始（3 步，約 5 分鐘）

需要 [Zotero 7+](https://www.zotero.org/) 和已登入的 [Claude Code](https://docs.claude.com/en/docs/claude-code)（終端機打 `claude` 能用），Python 3.11+。

```bash
pip install "paperflow[all] @ git+https://github.com/jdfiss/zotero-obsidian-paperflow"   # 1. 安裝
paperflow setup                                                                          # 2. 回答幾個問題
paperflow inbox                                                                          # 3. 開著這個視窗
```

`setup` 會幫你打開 Zotero、建議 Obsidian 裡的筆記資料夾、建「To read」資料夾（會先問你）、問要不要裝翻譯工具，最後全部檢查一次。之後在 arXiv 摘要頁按 Zotero Connector、選「To read」就好。

只有 Zotero＋Claude Code 時會寫簡短筆記（約 2 分鐘）。下面的進階功能都是選配，`paperflow setup` 會一一問你，之後隨時可以再跑一次。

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
- **全中文介面**：`notes.language = "zh-TW"` 時，投遞視窗、通知、Telegram 訊息、投遞資料夾（`要讀/`、`只存/`）、Zotero 附件名稱（`中英對照 - `）都是中文
- **用量紀錄**：每次 Claude 呼叫都記下來，`paperflow usage` 看每個步驟花多少
- **安全重試**：額度用完或登出會停下來並說明原因，30 分鐘後再試，同一個錯誤不會一直傳 Telegram

## 每天怎麼用

開著 `paperflow inbox`（Windows 用 `pythonw -m paperflow inbox` 不跳黑視窗，可放進開機啟動資料夾）。要讀一篇論文，三選一：

- 瀏覽器：在 arXiv **摘要頁**（`/abs/…`，不是 `/pdf/`）按 Zotero Connector，選 **To read**
- 桌面：把 PDF 拖進視窗，或丟進 `~/Desktop/paperflow-inbox/read-now/`
- Zotero：把條目拖進 **To read**

接著等通知。筆記寫好後，條目會移出「To read」，自動歸到最符合的主題資料夾。

## 進階（選配）

| 功能 | 得到什麼 | 怎麼開 |
|---|---|---|
| **深度筆記** | 方法、公式、圖表、批判（約 10 分鐘），取代簡短筆記 | 裝 [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) 外掛，再跑一次 `paperflow setup`（會自動把它指到你的筆記資料夾） |
| **翻譯** | 3 分鐘先讀前幾頁，完整中英對照掛回 Zotero | `setup` 會用 `uv` 幫你裝 pdf2zh-next；Bing 長段落修補自動套用 |
| **寫回 Zotero** | 中英對照掛在條目下、讀完自動歸檔、每日新論文 | [zotero-mcp](https://github.com/54yyyu/zotero-mcp)：`uv tool install zotero-mcp-server` → `zotero-mcp setup`，允許本機寫入 |
| **每日新論文** | 每天依主題挑新論文、一句話介紹、Obsidian 每日清單 | `setup` 問主題時填（需要「寫回 Zotero」） |
| **手機** | 筆記轉 PDF 傳到 Telegram | @BotFather 建 bot，設環境變數 `PAPERFLOW_TG_TOKEN`、`PAPERFLOW_TG_CHAT_ID` |

## 指令

平常只需要 `setup` 和 `inbox`，其他是給腳本和除錯用的：

```bash
paperflow doctor                 # 全部檢查，缺什麼告訴你怎麼補
paperflow run                    # 不開視窗、跑一次：每日新論文＋寫筆記＋Telegram 摘要
paperflow discover [--dry-run]
paperflow sync [--dry-run] [--redo 條目KEY]
paperflow teach 條目KEY          # 已有筆記的論文補寫教學筆記
paperflow usage                  # 每個步驟的 Claude 用量
paperflow patch-pdf2zh           # 手動套用 Bing 長段落修補
paperflow init                   # 產生完整註解版設定檔，手動編輯用
```

替條目加 `read` 標籤也會觸發，給習慣用標籤的人。

## 常見問題

| 狀況 | 怎麼辦 |
|---|---|
| Connector 顯示 Saving to… 但沒存進來 | 要在 arXiv 摘要頁按，不要在 `/pdf/` 頁；Zotero 要先開著 |
| 譯文長段落後面空白 | `paperflow patch-pdf2zh` 後 `sync --redo` |
| 標題被切成幾段翻（例如「計分 g … wi thheld」） | pdf2zh 依賴的 babeldoc 0.7 版面分析問題，等上游更新 |
| 額度用完 | 等額度恢復，視窗 30 分鐘後自動再試 |
| 存進 To read 沒反應 | `paperflow doctor`，資料夾名稱要和 `read_collection` 完全一樣 |

授權：MIT。呼叫但不包含 DeepPaperNote（MIT）、pdf2zh-next（AGPL-3.0，當獨立程式執行；修補只改你本機的安裝）、zotero-mcp（MIT）、Claude Code。詳見 [THIRD_PARTY.md](THIRD_PARTY.md)。

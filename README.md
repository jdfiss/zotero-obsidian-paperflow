# paperflow: save a paper, start reading in 3 minutes, get the notes on your phone

[![tests](https://github.com/jdfiss/zotero-obsidian-paperflow/actions/workflows/tests.yml/badge.svg)](https://github.com/jdfiss/zotero-obsidian-paperflow/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![Claude Code](https://img.shields.io/badge/Claude%20Code-skill%20%2B%20CLI-orange)

**Three commands to set up. Then save a paper into Zotero's "To read" folder (one click in the browser). Three minutes later its first pages
open side by side with a translation. A few minutes after that the full bilingual PDF is attached in Zotero, and
a deep Obsidian note with your highlights, why it matters to *your* research and links to related papers you
already have lands in your vault and on your phone as a PDF.** Want it explained step by step? One button writes
a teaching note too. New papers from arXiv and Hugging Face Daily Papers arrive in Zotero every day with a
one-sentence pitch.

Runs on your Claude Code login: no extra LLM API key, no server, no cron.

[繁體中文說明 → README.zh-TW.md](README.zh-TW.md) · For AI agents: [AGENTS.md](AGENTS.md) · [llms.txt](llms.txt) · [Changelog](CHANGELOG.md)

![First pages, side by side: original left, translation right, about 3 minutes after saving the paper](docs/images/bilingual.png)

| The inbox window and its popups | The deep note as a PDF on your phone |
|---|---|
| ![paperflow inbox: drop PDFs, watch Zotero, popups for start reading and done](docs/images/inbox.png) | ![Deep note rendered to PDF with typeset math](docs/images/note-pdf.png) |

## Quick start (3 steps, about 5 minutes)

You need [Zotero 7+](https://www.zotero.org/) and [Claude Code](https://docs.claude.com/en/docs/claude-code)
(logged in: `claude` works in a terminal). Python 3.11+.

```bash
pip install "paperflow[all] @ git+https://github.com/jdfiss/zotero-obsidian-paperflow"   # 1. install
paperflow setup                                                                          # 2. a few questions
paperflow inbox                                                                          # 3. keep this window open
```

`setup` starts Zotero, suggests a notes folder inside your Obsidian vault, creates the **To read** collection (it
asks first), offers to install the translator, and checks everything at the end. Then: open an arXiv abstract page,
click the Zotero Connector, pick **To read**. That's it.

With only Zotero + Claude Code you get a quick note (~2 min). Each extra below is optional; `paperflow setup`
offers them, and you can run it again any time.

## A real run

One 20-page arXiv paper (EGBO, RL for RAG), saved into "To read" at 14:45:30 on a laptop:

| Time | What you see |
|---|---|
| +0:00 | Inbox window: "1 paper to read" |
| **+2:36** | First 3 pages, side by side with the translation, open by themselves. Popup: *Start reading* / *Also write a teaching note* |
| +6:26 | Full bilingual PDF attached to the Zotero item and opened in Zotero |
| +10:53 | Deep note (figures, formulas, critique) + *My highlights* + *Relevance to my research* + *Related topics* in Obsidian; the item leaves "To read"; the note arrives in Telegram as a PDF |

Claude usage for that paper (`paperflow usage`): deep note 10 min, ≈ US$4.4 at API prices; personal sections
≈ US$0.4. On a Claude subscription that is quota, not money. Translation (Bing), Telegram and PDF rendering are free.

```text
Papers/RAG/<paper title>/
├── <paper title>.md              deep note + My highlights + Relevance + Related topics
├── Teach_<paper title>.md        only if you asked: concepts, worked example, the math with numbers, self-check
├── <paper title>.zh-TW.pdf       translated PDF (layout and formulas kept)
└── images/                       figures and tables cropped from the PDF
Zotero item
└── Bilingual - <paper title>.pdf original | translation, page by page
```

```mermaid
flowchart LR
  A[arXiv / HF Daily Papers] -->|discover, daily,<br/>one-line pitch| B[(Zotero)]
  W[Browser: Zotero Connector<br/>pick 'To read'] --> R
  X[Drag PDFs onto<br/>paperflow inbox] --> R
  B -->|drag into| R[Zotero 'To read']
  R --> S{paperflow sync}
  S -->|pdf2zh-next| T1[first 3 pages<br/>~3 min]
  T1 --> T2[full bilingual PDF<br/>attached in Zotero]
  S -->|claude -p + DeepPaperNote| D[deep note]
  D -->|claude -p| P[highlights, relevance,<br/>related topics]
  S -.button.-> TN[teaching note]
  P & TN --> O[(Obsidian)]
  P & TN -->|PDF| TG[Telegram]
```

## What's in it

| | What happens | Behind it |
|---|---|---|
| **Three ways in** | Browser: Zotero Connector → pick the "To read" collection. Desktop: drag PDFs onto the `paperflow inbox` window or into its folder. Zotero: drag any item into "To read" | Zotero connector API (local) |
| **Read in 3 minutes** | The first `preview_pages` pages are translated first and opened side by side; the rest follows from cache | [pdf2zh-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next) (optional, external) |
| **Bilingual PDF in Zotero** | Original \| translation page by page, attached to the item, opened in Zotero's reader | pdf2zh-next + `zotero-cli` |
| **Long paragraphs fixed** | pdf2zh-next's free Bing engine cuts every paragraph longer than 1000 characters (blank space where the rest should be). paperflow patches your local install to translate long paragraphs in chunks and clears the truncated cache | `paperflow/pdf2zh_patch.py` |
| **Deep note** | Method, formulas, embedded figures, critique | [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) via `claude -p` (or `engine = "quick"`) |
| **Your highlights** | Zotero annotations grouped by theme with page numbers and your comments | `claude -p` |
| **Relevance + related topics** | How the paper ties to your `research_interests`; `[[links]]` to related notes already in your vault, #tags, what to read next. Same call, almost no extra cost | `claude -p` |
| **Teaching note, on demand** | A long step-by-step explainer: concept map, analogies, a worked example, formulas with numbers plugged in, how to read the results table, critique, self-check with hidden answers. Press the button early and it is written in parallel with the deep note | `claude -p` |
| **On your phone** | Deep note and teaching note rendered to PDF (math typeset with KaTeX) and sent to Telegram | Chrome/Edge headless, Telegram Bot API |
| **Daily discovery** | New papers per topic into the matching collection, ranked by similarity to papers you keep, each with a one-sentence pitch in Zotero's Extra field and in Telegram | HF Daily Papers, arXiv API, [fastembed](https://github.com/qdrant/fastembed) |
| **Usage report** | Every Claude call is logged; `paperflow usage` shows minutes, tokens and API-price estimate per step | `claude -p --output-format json` |
| **Safe retries** | Out of Claude quota or logged out → it stops, says which, waits 30 min, and does not spam Telegram with the same error | |

## Daily use

Keep `paperflow inbox` open (Windows: `pythonw -m paperflow inbox`, no console window; put it in your startup
folder). To read a paper, do any one of:

- **Browser**: on the arXiv *abstract* page (`/abs/...`, not `/pdf/`), click the Zotero Connector and pick **To read**.
- **Desktop**: drag PDFs onto the window, or drop them into `~/Desktop/paperflow-inbox/read-now/`.
- **Zotero**: drag any item into **To read**.

Then wait for the popups. When the note is done the item leaves *To read* and is filed under the topic it matches.

| Popup | Buttons |
|---|---|
| 📖 Start reading (first pages ready) | Open first pages · **Also write a teaching note** · Zotero |
| ✅ Done | Open note · Write teaching note · Open bilingual · Zotero |
| ⚠ Stopped (quota / login) | retries by itself after 30 min, or press *Check now* |

## Optional extras

| Extra | What you get | How |
|---|---|---|
| **Deep notes** | method, formulas, figures, critique (~10 min) instead of a quick note | install the [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) Claude Code plugin, then run `paperflow setup` again (it points DeepPaperNote at your notes folder) |
| **Translation** | first pages in ~3 min, full side-by-side PDF in Zotero | `setup` installs [pdf2zh-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next) with `uv`; the Bing long-paragraph fix is applied automatically |
| **Zotero writes** | the bilingual PDF attached to the item, papers filed away after reading, daily papers | [zotero-mcp](https://github.com/54yyyu/zotero-mcp): `uv tool install zotero-mcp-server`, `zotero-mcp setup`, allow local writes |
| **Daily papers** | new papers per topic each morning, one-sentence pitch, a daily list in Obsidian | answer the topics question in `setup` (needs Zotero writes) |
| **Phone** | notes as PDF in Telegram | bot from @BotFather; set `PAPERFLOW_TG_TOKEN` and `PAPERFLOW_TG_CHAT_ID` |

## Commands

You only need `setup` and `inbox`. The rest is for scripting and fixing things:

```bash
paperflow doctor                 # check everything, print fixes
paperflow run                    # one-shot instead of the window: discover once a day, sync, Telegram summary
paperflow discover [--dry-run]   # add today's papers to Zotero
paperflow sync [--dry-run]       # process everything in "To read"
paperflow sync --redo ITEMKEY    # rewrite one note
paperflow teach ITEMKEY          # add a teaching note to a paper that already has a note
paperflow usage                  # Claude minutes / tokens / API-price estimate per step
paperflow patch-pdf2zh           # apply the Bing long-paragraph fix by hand
paperflow init                   # the full commented config, for hand editing
```

`ITEMKEY` is the 8-character key in the item's `zotero://select/library/items/XXXXXXXX` link. Tagging an item
`read` also starts the flow, for people who prefer tags over the collection.

## Configuration reference

Everything lives in `paperflow.toml` (see [`config.example.toml`](paperflow/config.example.toml), every key is
commented). The ones people change most:

| Key | Default | Meaning |
|---|---|---|
| `zotero.read_collection` | `"To read"` | saving into this collection starts the flow |
| `zotero.move_out_after_notes` | `true` | move the item out and tag it `read` when done |
| `notes.engine` | `"auto"` | DeepPaperNote when installed, else `"quick"`; or force either |
| `notes.language` | `"en"` | `"en"` or `"zh-TW"` for the sections paperflow writes |
| `ui.language` | = `notes.language` | window, popups and Telegram: `"en"` or `"zh-TW"` (add more in `i18n.py`) |
| `zotero.fallback_collection` | `""` | where a paper that matches no topic is filed |
| `notes.teaching` | `"ask"` | `"ask"` (button), `"always"`, `"off"` |
| `notes.related_topics` | `true` | the Related topics section |
| `translate.preview_pages` | `3` | first pages translated first; `0` = off |
| `translate.dual` / `attach_dual` | `true` | side-by-side PDF attached in Zotero |
| `telegram.send_note_pdfs` | `true` | notes as PDF to Telegram |
| `discover.one_liners` | `true` | one-sentence pitch per new paper |

## Cost and speed

Measured on real papers (Claude Opus via Claude Code; API-price estimates, `paperflow usage` shows yours):

| Step | Time | ≈ API price |
|---|---|---|
| Deep note (DeepPaperNote) | 8–10 min | US$4.4–5.9 |
| Highlights + relevance + related topics | < 1 min | US$0.4–0.5 |
| Quick note (`engine = "quick"`) | 2 min | US$2.4 |
| Teaching note | ~10 min | similar to the deep note, so it is opt-in |
| Translation, Telegram, PDF rendering | 3 + 4 min | free |

Most of the deep-note cost is re-reading cached context across its ~75 agent turns. If you run out of quota,
use `engine = "quick"` for papers you only skim.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Connector shows "Saving to..." but nothing arrives | Save from the arXiv **abstract** page, not the `/pdf/` viewer. Zotero must be open (otherwise the Connector saves to zotero.org) |
| Translation has blank gaps after long paragraphs | Old pdf2zh-next cache: `paperflow patch-pdf2zh` (patches and clears truncated cache entries), then `sync --redo` |
| A heading is translated in pieces ("Scorin g ... wi thheld") | Upstream layout bug in babeldoc 0.7 (pdf2zh-next pins `<0.8`); harmless, waiting for an upstream release |
| "Claude usage limit reached" | Wait for the quota to reset; the inbox retries after 30 min |
| "Claude Code is logged out" | `claude auth login` |
| Nothing happens when saving into "To read" | `paperflow doctor`; the collection name must match `read_collection` exactly |
| Item stays in "To read" | `zotero-cli` needs local writes enabled (`zotero-mcp setup`) |

## Notes on behaviour

- Nothing is written to `zotero.sqlite`. Reads go through the local API; writes (add paper, attach PDF, move out
  of "To read", one-liner in Extra) go through `zotero-cli`.
- Papers added by `discover` only carry a link; `sync` downloads the arXiv PDF to `state_dir/downloads`.
- A paper seen once by `discover` is never re-added, even if you delete it.
- Only one sync runs at a time (lock file), so the window and a manual run never write the same paper twice.

## Use it from an agent

This repo is also a Claude Code skill (`skills/paperflow/SKILL.md`). An agent can install and run it by
following [AGENTS.md](AGENTS.md).

## Related projects

| Project | What it does | How paperflow differs |
|---|---|---|
| [zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily) | daily arXiv recommendations by email, ranked against your Zotero | paperflow puts papers into Zotero and then reads, translates and notes them |
| [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) | one deep Obsidian note per paper, on request | paperflow triggers it from Zotero and adds highlights, relevance, related topics, translation, teaching note |
| [zotero-mcp](https://github.com/54yyyu/zotero-mcp) | lets an assistant read and edit Zotero | paperflow is an unattended pipeline built on top of it |
| [PDFMathTranslate-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next) | layout-preserving PDF translation | used as the translation step, with a fix for long paragraphs |

## Credits and licences

paperflow is MIT. It calls, but does not include, DeepPaperNote (MIT), pdf2zh-next (AGPL-3.0, run as a separate
program; the Bing fix edits only your local install), zotero-mcp (MIT), Claude Code, markdown-it-py (MIT),
KaTeX (MIT) and tkinterdnd2 (MIT). Similarity ranking follows the idea of
[TideDra/zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily) (re-implemented). See
[THIRD_PARTY.md](THIRD_PARTY.md).

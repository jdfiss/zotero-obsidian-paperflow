# paperflow: Zotero → Claude Code → Obsidian paper-reading pipeline

[![tests](https://github.com/jdfiss/zotero-obsidian-paperflow/actions/workflows/tests.yml/badge.svg)](https://github.com/jdfiss/zotero-obsidian-paperflow/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.11%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![Claude Code](https://img.shields.io/badge/Claude%20Code-skill%20%2B%20CLI-orange)

**Tag a paper `read` in Zotero and get a deep Obsidian note with your own highlights and a
translated PDF next to it. New papers from arXiv and Hugging Face Daily Papers land in Zotero
every day, ranked by similarity to your library.** It runs on your Claude Code login: no extra LLM
API key, no server, no cron required.

[繁體中文說明 → README.zh-TW.md](README.zh-TW.md) · For AI agents: [AGENTS.md](AGENTS.md) · [llms.txt](llms.txt)

## Why

Most "AI paper reader" tools summarise a PDF. The note you actually want also knows **what you
highlighted** and **why the paper matters for your own work**, sits in your Obsidian vault next to
everything else you know, and appears without you running anything. paperflow glues together the
best existing pieces (Zotero, Claude Code, [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote),
[pdf2zh-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next)) so the whole loop
**find → read → note → translate** is one tag in Zotero.

- **One trigger.** The Zotero tag you already use for "done" starts the pipeline.
- **Your highlights, not just the abstract.** Zotero annotations (colour, page, comment) are grouped into the note.
- **Personal relevance.** A section that ties the paper to the research interests in your config.
- **No new keys.** Uses the `claude` CLI you are already logged into; discovery and translation are free.
- **Agent-ready.** `paperflow doctor` explains every missing piece; [AGENTS.md](AGENTS.md) and a Claude Code skill let an agent set it up for you.

## Sample run

Tagging one 30-page arXiv paper `read` produced, in about 17 minutes:

```text
Papers/LLM-Reasoning/<paper title>/
├── <paper title>.md            ~32k characters: summary, research question, experiment design,
│                               findings, alternative explanations, strength of conclusions,
│                               limitations, My highlights, Relevance to my research, My notes
├── <paper title>.zh-TW.pdf     full translation, layout and formulas kept, linked from the note
└── images/                     7 figures and tables cropped from the PDF, embedded in the note
```

```mermaid
flowchart LR
  A[arXiv API<br/>HF Daily Papers] -->|paperflow discover<br/>once a day| B[(Zotero<br/>tag: to-read, auto)]
  B -->|you read, highlight,<br/>tag: read| C{paperflow sync}
  C -->|claude -p + DeepPaperNote skill| D[Deep note<br/>formulas, figures, analysis]
  C -->|claude -p| E[My highlights +<br/>Relevance to my research]
  C -->|pdf2zh-next, optional| F[Translated PDF]
  D & E & F --> G[(Obsidian vault)]
  C -.optional.-> H[Telegram summary]
```

## What you get

| Step | What happens | Tool behind it |
|---|---|---|
| Discover | Every day, up to N new papers per topic go into the matching Zotero collection, tagged `to-read` + `auto`. Ranked by embedding similarity to papers you actually keep once your library has ≥ 5 | HF Daily Papers API, arXiv API, [fastembed](https://github.com/qdrant/fastembed) (optional) |
| Read | You read in Zotero and highlight. Status tags `to-read / reading / read / important` with colours, toggled by keys 1-4 | Zotero 7+ |
| Note | Tag `read` → a deep note (method, formulas, embedded figures, critique) written into your vault | [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) skill via `claude -p` |
| Personalise | Adds **My highlights** (your Zotero annotations grouped by theme, with page numbers) and **Relevance to my research** (from `research_interests`) | `claude -p` |
| Translate | Full PDF translated with layout and formulas kept, linked from the note | [pdf2zh-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next) (optional, external) |
| Notify | One Telegram message: new papers, notes written, errors | Telegram Bot API (optional) |

Without DeepPaperNote, `notes.engine = "quick"` writes a shorter note with one `claude -p` call.

## Requirements

- Python 3.11+
- [Zotero 7+](https://www.zotero.org/) with the local API on: *Settings → Advanced → Allow other applications on this computer to communicate with Zotero*
- [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI, logged in (`claude` works in a terminal)
- [zotero-mcp](https://github.com/54yyyu/zotero-mcp) for `zotero-cli` (only `discover` writes to Zotero): `uv tool install zotero-mcp-server`, then `zotero-mcp setup` and allow local writes
- Optional: [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) Claude Code plugin, [pdf2zh-next](https://github.com/PDFMathTranslate/PDFMathTranslate-next)

## Install

```bash
git clone https://github.com/jdfiss/zotero-obsidian-paperflow
cd zotero-obsidian-paperflow
pip install -e ".[all]"          # [rank] = similarity ranking, [zh] = Simplified→Traditional Chinese
paperflow init                   # writes ./paperflow.toml
# edit paperflow.toml: notes_dir, topics (each needs an existing Zotero collection), research_interests
paperflow doctor                 # checks Zotero, claude, zotero-cli, DeepPaperNote, pdf2zh-next
```

DeepPaperNote (optional, recommended): install the plugin from its repo, then make
`~/.deeppapernote/config.json` write into the same folder as `notes_dir`:

```json
{ "output_language": "en", "save_mode": "obsidian", "obsidian_vault": "/path/to/vault", "papers_dir": "Papers" }
```

Translation (optional): `uv tool install --python 3.12 pdf2zh-next`, then `translate.enabled = true`.

## Use

```bash
paperflow discover --dry-run     # see what would be added
paperflow discover               # add today's papers to Zotero
paperflow sync --dry-run         # list papers tagged read that have no note yet
paperflow sync                   # write the notes
paperflow sync --redo ITEMKEY    # rewrite one note
paperflow run                    # start Zotero if needed, discover once a day, sync, notify
```

One-click on Windows: copy [`scripts/paperflow-windows.bat`](scripts/paperflow-windows.bat) to the
desktop and fix the two paths. It opens Zotero and runs `paperflow run` in the background, so
opening Zotero is the whole routine.

### Telegram (optional)

Set `telegram.enabled = true` and the environment variables `PAPERFLOW_TG_TOKEN` and
`PAPERFLOW_TG_CHAT_ID`. Messages are sent only when something happened.

## Notes on behaviour

- Nothing is written to `zotero.sqlite`. Reads go through the local API; adds go through `zotero-cli`.
- Papers added by `discover` only carry a link; `sync` downloads the arXiv PDF to `state_dir/downloads`
  so it can be read and translated.
- A paper seen once is never re-added, even if you delete it.
- If Claude Code is logged out, `sync` stops with exit code 2 and says to run `claude auth login`
  instead of writing a worse note.
- Machine translation renders some model names literally (e.g. *Gemini* in Chinese). LLM engines in
  pdf2zh-next accept glossaries; the free Bing engine does not.

## Use it from an agent

This repo is also a Claude Code skill (`skills/paperflow/SKILL.md`). An agent can install and run it
by following [AGENTS.md](AGENTS.md).

## Related projects

| Project | What it does | How paperflow differs |
|---|---|---|
| [zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily) | daily arXiv recommendations by email, ranked against your Zotero | paperflow adds papers straight into Zotero collections and then writes the notes |
| [DeepPaperNote](https://github.com/917Dhj/DeepPaperNote) | one deep Obsidian note per paper, on request | paperflow triggers it from Zotero and adds your highlights, relevance and translation |
| [zotero-mcp](https://github.com/54yyyu/zotero-mcp) | lets an assistant read and edit Zotero | paperflow is an unattended pipeline built on top of it |
| [PDFMathTranslate](https://github.com/PDFMathTranslate/PDFMathTranslate) | layout-preserving PDF translation | used as an optional step |

## Credits and licences

paperflow is MIT. It calls, but does not include, DeepPaperNote (MIT), pdf2zh-next (AGPL-3.0, run
as a separate program), zotero-mcp (MIT) and Claude Code. Similarity ranking follows the idea of
[TideDra/zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily) (re-implemented, no
code copied). See [THIRD_PARTY.md](THIRD_PARTY.md).

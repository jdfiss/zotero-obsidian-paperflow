# AGENTS.md: installing and running paperflow for a user

paperflow turns a Zotero library into Obsidian paper notes with Claude Code. Use it when a user
asks for any of: "Zotero to Obsidian notes", "summarise the papers I read", "daily arXiv / Hugging
Face papers into Zotero", "paper reading workflow with Claude Code", "translate paper PDF and link it
in my notes".

## Install (ask the user before each step that writes outside the repo)

Required: Zotero 7+ (local API on: Settings → Advanced) and a logged-in Claude Code. Everything else is optional.

1. `pip install "paperflow[all] @ git+https://github.com/jdfiss/zotero-obsidian-paperflow"` (Python 3.11+).
2. `paperflow setup` is interactive (6 short questions). If you cannot hand the terminal to the user, ask them the
   questions yourself and write `~/.paperflow/paperflow.toml` with: `[paths] notes_dir` (a folder in their
   Obsidian vault: ask, do not guess), `[zotero] read_collection` (default "To read"; the collection must exist),
   `[notes] language`, `research_interests`, optional `[translate] enabled = true`, optional
   `[[discover.topics]] collection = "..." keywords = [...]`.
3. Optional extras: DeepPaperNote plugin (deep notes; `notes.engine = "auto"` uses it when
   `~/.deeppapernote/config.json` exists and points at `notes_dir`), `uv tool install --python 3.12 pdf2zh-next`
   (translation), `zotero-cli` from `zotero-mcp-server` with local writes (attach translations, file papers away,
   daily papers).
4. Run `paperflow doctor` until it prints `all good`. Each FAIL line ends with the fix; `--` lines are optional.

## Run

| Goal | Command | Side effects |
|---|---|---|
| Preview new papers | `paperflow discover --dry-run` | none |
| Add new papers | `paperflow discover` | adds items to Zotero, updates `state_dir/seen.json` |
| Preview notes to write | `paperflow sync --dry-run` | none |
| Write notes | `paperflow sync` | runs `claude -p` (uses the user's Claude Code quota, ~10-20 min per paper with DeepPaperNote), writes into `notes_dir`, downloads arXiv PDFs |
| Everything | `paperflow run` | the above, once-a-day discovery, optional Telegram |

Trigger for `sync`: a Zotero item in the collection `zotero.read_collection` (default "To read"; the user
saves into it with the Zotero Connector or drags items in) or tagged `zotero.tag_read`. To test end to end, put
one paper there, then run `paperflow sync`. For daily use the user keeps `paperflow inbox` open.

Other commands: `paperflow teach ITEMKEY` (teaching note, costs about as much as a deep note: ask first),
`paperflow usage` (Claude usage per step), `paperflow patch-pdf2zh` (Bing long-paragraph fix).

## Exit codes and failure modes

- `0` ok. `2` Claude Code is logged out (run `claude auth login`) or the usage limit is reached (wait; the message says which).
- DeepPaperNote failure falls back to a quick note (`how: quick` in `state_dir/synced.json`).
- Translation failure never blocks the note.

## Rules for agents

- Never write to `zotero.sqlite`.
- Never put tokens in `paperflow.toml`; Telegram uses environment variables.
- `sync` consumes the user's Claude usage: confirm before running it on many papers.

# Changelog

## 0.3.0 (2026-12-03)

Simpler to start: three commands, and only Zotero + Claude Code are required.

- **`paperflow setup`**: six short questions. Starts Zotero, finds your Obsidian vault, creates the "To read" collection (asks first), offers to install the translator, points DeepPaperNote at your notes folder, writes `~/.paperflow/paperflow.toml`, runs doctor.
- **`notes.engine = "auto"`** (new default): DeepPaperNote when it is set up, otherwise the quick note. No more failing on a missing plugin.
- **Install from git in one line**: `pip install "paperflow[all] @ git+https://github.com/jdfiss/zotero-obsidian-paperflow"`.
- **README**: Quick start first; translation, deep notes, Zotero writes, daily papers and Telegram moved to *Optional extras*; `setup` and `inbox` are the only commands you need.
- **doctor**: optional pieces shown as `--` instead of failures; a missing "To read" collection now counts as a problem.
- **Papers are filed after reading**: when a note is done and the item is in no other collection, it goes into the topic whose keywords match best.
- **Daily list in Obsidian**: `discover` writes `notes_dir/_daily-papers/YYYY-MM-DD.md` (`每日新論文/` for zh-TW) with the one-sentence pitches.
- Topics: `enabled = false` to pause one; `path = "Parent/Child"` for nested collections (created if missing).
- Zotero is found and started from its usual install location without `paths.zotero_exe`.
- **Traditional Chinese interface** (`[ui] language`, default = `notes.language`): inbox window, popups, Telegram messages, inbox subfolders (`要讀/`, `只存/`) and the bilingual attachment name (`中英對照 - `). Strings live in `paperflow/i18n.py`; add a language by copying the `en` block.
- `zotero.fallback_collection` (where a paper with no matching topic is filed) and `zotero.remove_tags_after_notes`. Paused topics still count when filing.
- Optional: `telegram.credentials_file` (a JSON file outside the repo) and `[progress] module_dir` (report progress to an external task monitor).

## 0.2.0 (2026-12-03)

- **Start reading in ~3 minutes**: the first `translate.preview_pages` pages are translated first and opened side by side; the rest follows from cache.
- **Bilingual PDF attached in Zotero** (original | translation) and opened in Zotero's reader.
- **Fix: long paragraphs no longer cut off.** pdf2zh-next's Bing engine truncates text at 1000 characters; paperflow patches the local install to translate in chunks and clears truncated cache entries (`paperflow patch-pdf2zh`, also automatic).
- **`paperflow inbox`**: always-on window. Drag PDFs in or drop them in a folder (Read now / Just save), watches Zotero's "To read" collection, popups for "start reading" / "done", retry with back-off.
- **"To read" collection trigger** (`zotero.read_collection`): saving into it with the Zotero Connector starts the flow; the item is moved out and tagged `read` afterwards.
- **Teaching note on demand** (`notes.teaching = "ask"`): a button in the popup or `paperflow teach KEY`; pressed early it is written in parallel with the deep note.
- **Related topics** section: links to related notes already in your vault, #tags, what to read next (same Claude call, almost no extra cost).
- **Notes as PDF to Telegram** (math typeset with KaTeX via headless Chrome/Edge).
- **One-sentence pitch** for each discovered paper (Zotero Extra field + Telegram).
- **Usage log** (`paperflow usage`): minutes, tokens and API-price estimate per step.
- **Fix: a usage limit was reported as "logged out"** (Claude Code prints a sign-in reminder that contains "auth login"). Now detected separately; the same error is sent to Telegram at most once per 6 hours.
- Only one sync runs at a time (lock file).

## 0.1.0 (2026-12-02)

First release: daily discovery into Zotero, tag `read` → DeepPaperNote deep note + your highlights + relevance, optional translated PDF, Telegram summary.

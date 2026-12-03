# Changelog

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

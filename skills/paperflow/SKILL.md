---
name: paperflow
description: Zotero → Obsidian paper notes with Claude Code. Use when the user wants notes for papers they read in Zotero, daily new papers from arXiv or Hugging Face Daily Papers added to Zotero, their Zotero highlights summarised into Obsidian, or a paper PDF translated and linked in the note. Also for installing or debugging the paperflow CLI.
---

# paperflow

The `paperflow` CLI (this repo) does the work; this skill tells you how to drive it.

1. Check setup: run `paperflow doctor`. Fix each FAIL with the fix it prints; ask the user for
   anything personal (vault folder, topics, research interests) instead of guessing.
2. What the user asked for → command:
   - "find new papers" → `paperflow discover --dry-run`, show the list, then `paperflow discover`
   - "write notes for what I read" → `paperflow sync --dry-run`, confirm the count (each paper
     takes 10-20 min of Claude usage with DeepPaperNote), then `paperflow sync`
   - "redo the note for X" → find the Zotero item key, `paperflow sync --redo KEY`
   - "do everything" → `paperflow run`
3. After `sync`, open the note path it printed and check that it has the
   highlights and relevance sections and, if translation is on, a link to the translated PDF.
4. Exit code 2 means Claude Code is logged out: tell the user to run `claude auth login`.

Full reference: README.md and AGENTS.md at the repo root.

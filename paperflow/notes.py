"""Write an Obsidian note for one paper with Claude Code in headless mode (`claude -p`).

engine = "deeppapernote": the DeepPaperNote skill (MIT, github.com/917Dhj/DeepPaperNote) writes the
         deep note body; paperflow then adds "My highlights" and "Relevance to my research" from your
         Zotero annotations and `research_interests`.
engine = "quick":         one `claude -p` call writes a shorter note directly (also the fallback
         when DeepPaperNote fails).

Runs on your Claude Code login (subscription or API key, whatever `claude` uses). No other key.
"""
from __future__ import annotations

import datetime
import os
import re
import subprocess
import time

from .config import Config

DPN_TOOLS = "Bash Read Write Edit Glob Grep WebFetch WebSearch Agent Skill TodoWrite"

HEADINGS = {
    "en": {"highlights": "My highlights", "relevance": "Relevance to my research", "no_hl": "No highlights yet.",
           "open": "Open in Zotero", "zh_pdf": "Translated PDF", "original": "Original",
           "mine": "## My notes"},
    "zh-TW": {"highlights": "我畫的重點", "relevance": "跟我的方向有什麼關係", "no_hl": "還沒有畫重點",
              "open": "在 Zotero 開啟", "zh_pdf": "中文版 PDF", "original": "原文",
              "mine": "## 我的筆記"},
}


def h(cfg: Config, k: str) -> str:
    return HEADINGS.get(cfg.note_language, HEADINGS["en"])[k]


class LoginExpired(RuntimeError):
    pass


AUTH_HINTS = ("auth login", "/login", "not logged in", "invalid api key", "oauth token has expired",
              "authentication_error", "401")


def claude(prompt: str, tools: str, timeout: int) -> str:
    r = subprocess.run(["claude", "-p", "--allowedTools", tools, "--output-format", "text"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, shell=(os.name == "nt"))
    out = ((r.stdout or "") + (r.stderr or "")).lower()
    if r.returncode != 0 and any(x in out for x in AUTH_HINTS):
        raise LoginExpired("Claude Code is logged out: run `claude auth login`, then run paperflow again")
    if r.returncode != 0:
        raise RuntimeError(f"claude -p failed ({r.returncode}): {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", s).strip()[:80]


def authors(d: dict) -> str:
    return ", ".join(f"{c.get('lastName', '')} {c.get('firstName', '')}".strip() or c.get("name", "")
                     for c in d.get("creators", []))


def paper_ref(d: dict) -> str:
    """Title + DOI / arXiv id / URL, for DeepPaperNote to identify the paper."""
    ref = [d.get("title", "")]
    if d.get("DOI"):
        ref.append("DOI " + d["DOI"])
    blob = " ".join([d.get("url", ""), d.get("extra", ""), d.get("archiveID", "")])
    m = re.search(r"(\d{4}\.\d{4,5})", blob)
    if m and "arxiv" in blob.lower():
        ref.append("arXiv " + m.group(1))
    elif d.get("url"):
        ref.append(d["url"])
    return "; ".join(ref)


def to_zh_tw(text: str) -> str:
    import opencc  # pip install opencc-python-reimplemented
    t = opencc.OpenCC("s2twp").convert(text)
    return t.replace("“", "「").replace("”", "」").replace("‘", "『").replace("’", "』")


def personal_prompt(cfg: Config, note_path, d: dict, topics: list[str], notes: list[str]) -> str:
    return f"""You are finishing a paper note for {cfg.reader_profile}. Read the full note at: {note_path}
Paper: {d.get('title')}; Zotero collections: {', '.join(topics) or 'none'}

Their Zotero highlights and comments (colors are their own categories):
{chr(10).join(notes) if notes else '(none)'}

Output ONLY these two Markdown sections, written in {cfg.note_language}, plain language, no code fences,
no preface, nothing already in the note:

## {h(cfg, 'highlights')}
(group their highlights by theme with page numbers and keep their comments; if there are none write "{h(cfg, 'no_hl')}")
## {h(cfg, 'relevance')}
(their research interests: {cfg.research_interests or 'not specified'}. Be concrete: how could they use this
paper, what follow-up project could it become)

Never invent numbers the paper does not report."""


def quick_prompt(cfg: Config, d: dict, topics: list[str], pdf: str | None, notes: list[str]) -> str:
    src = (f"The PDF is at: {pdf}. Read it with the Read tool; do not rely on the abstract only."
           if pdf else "No PDF is available: work from the abstract and say so at the top of the note.")
    return f"""Write a reading note for {cfg.reader_profile}, in {cfg.note_language}, plain language; keep the
English term the first time a technical term appears.

Paper
- Title: {d.get('title')}
- Authors: {authors(d)}
- Date: {d.get('date', '')}
- Venue: {d.get('publicationTitle') or d.get('repository') or d.get('url', '')}
- Zotero collections: {', '.join(topics) or 'none'}
- Abstract: {d.get('abstractNote', '')}

Their Zotero highlights and comments:
{chr(10).join(notes) if notes else '(none)'}

{src}

Output the note body only (Markdown, no code fences, no preface), with these sections:
## One-sentence summary
## Problem
## Method (steps or a table; explain every symbol in formulas)
## Experiments and results (key numbers, baselines)
## {h(cfg, 'highlights')}
## Limitations and open questions
## {h(cfg, 'relevance')} (their interests: {cfg.research_interests or 'not specified'})
## Further reading (2-4 papers cited in it, full titles)

Never invent numbers; write "not stated in the paper" when unsure."""


def run_dpn(cfg: Config, d: dict, pdf: str | None):
    """Call DeepPaperNote; return the path of the note it wrote under notes_dir."""
    start = time.time() - 5
    prompt = (f"Use the deeppapernote skill to generate a deep note for this paper: {paper_ref(d)}"
              + (f". Local PDF: {pdf}" if pdf else "")
              + ". Do not ask me questions; use the saved configuration and save it to the vault.")
    claude(prompt, DPN_TOOLS, timeout=3600)
    found = [f for f in cfg.notes_dir.rglob("*.md")
             if f.stat().st_mtime > start and not f.name.startswith("_")]
    if not found:
        raise RuntimeError(f"DeepPaperNote finished but wrote no note under {cfg.notes_dir} "
                           "(check papers_dir in ~/.deeppapernote/config.json)")
    return max(found, key=lambda f: f.stat().st_size)


def frontmatter_extra(item: dict, topics: list[str]) -> str:
    return (f"zotero: zotero://select/library/items/{item['key']}\n"
            + "topics: [" + ", ".join(f'"{t}"' for t in topics) + "]\n"
            + "source: paperflow\n")


def finalize(cfg: Config, note, item: dict, topics: list[str], notes: list[str], zh_pdf):
    """Language conversion, Zotero link, translated-PDF link, and the two personal sections."""
    d = item["data"]
    text = note.read_text(encoding="utf-8")
    out = note
    if note.name.endswith(".zh-CN.md") and cfg.convert_zh_cn_to_zh_tw:
        text = to_zh_tw(text)
        out = note.with_name(note.name[: -len(".zh-CN.md")] + ".md")
    if text.startswith("---\n") and "\n---" in text[4:]:
        end = text.index("\n---", 4)
        text = text[: end + 1] + frontmatter_extra(item, topics) + text[end + 1:]
    links = f"> [{h(cfg, 'open')}](zotero://select/library/items/{item['key']})"
    if zh_pdf:
        links += f" · [[{zh_pdf.name}|{h(cfg, 'zh_pdf')}]]"
    text = re.sub(r"^(# .+\n)", lambda m: m.group(1) + "\n" + links + "\n", text, count=1, flags=re.M)
    out.write_text(text, encoding="utf-8")
    extra = claude(personal_prompt(cfg, out, d, topics, notes), "Read", timeout=900)
    marker = re.search(r"^" + re.escape(h(cfg, "mine")), text, flags=re.M)
    text = (text[: marker.start()] + extra + "\n\n" + text[marker.start():]) if marker \
        else text.rstrip() + "\n\n" + extra + "\n"
    out.write_text(text, encoding="utf-8")
    if out != note:
        note.unlink()
    return out


def write_quick(cfg: Config, item: dict, topics: list[str], body: str):
    d = item["data"]
    key = d.get("citationKey") or item["key"]
    title = d.get("title", key)
    year = (re.search(r"\d{4}", d.get("date", "")) or [""])[0]
    path = cfg.notes_dir / f"{safe_name(key)}.md"
    fm = "\n".join([
        "---",
        f'title: "{title.replace(chr(34), chr(39))}"',
        f"year: {year or 'null'}",
        f"citekey: {key}",
        f"url: {d.get('url', '')}",
        frontmatter_extra(item, topics).rstrip(),
        f"created: {datetime.date.today().isoformat()}",
        "---",
    ])
    head = f"# {title}\n\n> [{h(cfg, 'open')}](zotero://select/library/items/{item['key']})"
    if d.get("url"):
        head += f" · [{h(cfg, 'original')}]({d['url']})"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{fm}\n\n{head}\n\n{body}\n", encoding="utf-8")
    return path

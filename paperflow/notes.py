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
import json
import os
import pathlib
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from .config import Config

DPN_TOOLS = "Bash Read Write Edit Glob Grep WebFetch WebSearch Agent Skill TodoWrite"

HEADINGS = {
    "en": {"highlights": "My highlights", "relevance": "Relevance to my research", "no_hl": "No highlights yet.",
           "open": "Open in Zotero", "zh_pdf": "Translated PDF", "original": "Original",
           "mine": "## My notes", "related": "Related topics", "teach": "Teaching note (step by step)",
           "teach_prefix": "Teach_", "deep": "Deep note", "teach_label": "Teaching note"},
    "zh-TW": {"highlights": "我畫的重點", "relevance": "跟我的方向有什麼關係", "no_hl": "還沒有畫重點",
              "open": "在 Zotero 開啟", "zh_pdf": "中文版 PDF", "original": "原文",
              "mine": "## 我的筆記", "related": "相關主題", "teach": "教學筆記（白話版）",
              "teach_prefix": "教學_", "deep": "深度筆記", "teach_label": "教學筆記"},
}


def h(cfg: Config, k: str) -> str:
    return HEADINGS.get(cfg.note_language, HEADINGS["en"])[k]


class LoginExpired(RuntimeError):
    """Claude Code cannot run right now (logged out or usage limit reached). Stop and retry later."""


AUTH_HINTS = ("auth login", "/login", "not logged in", "invalid api key", "oauth token has expired",
              "authentication_error")  # not a bare "401": paper text and URLs contain it
LOGIN_MSG = "Claude Code is logged out: run `claude auth login`, then run paperflow again"
LIMIT_MSG = "Claude usage limit reached: paperflow will retry later (the inbox window waits 30 minutes)"
USAGE_LOG: pathlib.Path | None = None  # set by sync/discover: one JSON line per claude call


def classify_failure(returncode: int, stdout: str, stderr: str) -> str | None:
    """'limit', 'login' or None. Claude Code prints a 'this sign-in can end ... run claude auth login'
    reminder on every call, so that line is ignored (it made a usage limit look like a logout)."""
    if returncode == 0:
        return None
    out = "\n".join(ln for ln in (stdout + "\n" + stderr).lower().splitlines() if "sign-in can end" not in ln)
    if "limit" in out and any(w in out for w in ("usage", "reset", "hit your")):
        return "limit"
    if any(x in out for x in AUTH_HINTS):
        return "login"
    return None


def log_usage(task: str, data: dict, paper: str = "") -> None:
    """cost_usd is Claude Code's API-price estimate; on a subscription it is quota, not money."""
    if not USAGE_LOG:
        return
    u = data.get("usage") or {}
    rec = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "task": task, "paper": paper[:60],
           "cost_usd": round(data.get("total_cost_usd") or 0, 4),
           "minutes": round((data.get("duration_ms") or 0) / 60000, 1), "turns": data.get("num_turns"),
           "input_tokens": sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                       "cache_read_input_tokens")),
           "output_tokens": u.get("output_tokens"), "ok": not data.get("is_error")}
    try:
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def claude(prompt: str, tools: str, timeout: int, task: str = "other", paper: str = "") -> str:
    cmd = ["claude", "-p"] + (["--allowedTools", tools] if tools else []) + ["--output-format", "json"]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, shell=(os.name == "nt"))
    try:
        data = json.loads(r.stdout)
    except ValueError:
        data = {"result": r.stdout, "is_error": r.returncode != 0}
    log_usage(task, data, paper)
    kind = classify_failure(r.returncode, r.stdout or "", r.stderr or "")
    if kind:
        raise LoginExpired(LIMIT_MSG if kind == "limit" else LOGIN_MSG)
    if r.returncode != 0 or data.get("is_error"):
        raise RuntimeError(f"claude -p failed ({r.returncode}): "
                           f"{(r.stderr or str(data.get('result', ''))).strip()[-300:]}")
    return str(data.get("result") or "").strip()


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


def library_notes(cfg: Config, exclude=None, limit: int = 150) -> list[tuple[str, str]]:
    """Paper notes already in notes_dir as (note name, title), for the related-topics links."""
    out = []
    prefix = h(cfg, "teach_prefix")
    for f in cfg.notes_dir.rglob("*.md"):
        if (f == exclude or f.name.startswith(("_", prefix)) or f.name.endswith(".zh-CN.md")
                or any(part.startswith("_") or part == "每日新論文" for part in f.relative_to(cfg.notes_dir).parts[:-1])):
            continue
        m = re.search(r'^title:\s*"?(.+?)"?\s*$', f.read_text(encoding="utf-8", errors="replace")[:1500], flags=re.M)
        out.append((f.stem, m.group(1) if m else f.stem))
        if len(out) >= limit:
            break
    return out


def personal_prompt(cfg: Config, note_path, d: dict, topics: list[str], notes: list[str]) -> str:
    related = ""
    if cfg.related_topics:
        lib = "\n".join(f"- [[{stem}]]: {title}" for stem, title in library_notes(cfg, note_path)) or "(none yet)"
        related = f"""
## {h(cfg, 'related')}
(1) Related notes in their library: pick only truly related ones from the list below (at most 5), one line each,
"- [[note name]]: relation (same method / contrast / extension / contradicts ...)", copying the note name exactly.
If none is related, say so.
(2) Topics: 3-6 tags on one line, written as #tags without spaces (e.g. #GRPO #reward-hacking).
(3) Next to read: 2-4 search keywords, or papers this paper cites that are worth reading next
(authors, year, title; only papers it actually cites).

Their library (note name: title):
{lib}
"""
    return f"""You are finishing a paper note for {cfg.reader_profile}. Read the full note at: {note_path}
Paper: {d.get('title')}; Zotero collections: {', '.join(topics) or 'none'}

Their Zotero highlights and comments (colors are their own categories):
{chr(10).join(notes) if notes else '(none)'}

Output ONLY these Markdown sections, written in {cfg.note_language}, plain language, no code fences,
no preface, nothing already in the note:

## {h(cfg, 'highlights')}
(group their highlights by theme with page numbers and keep their comments; if there are none write "{h(cfg, 'no_hl')}")
## {h(cfg, 'relevance')}
(their research interests: {cfg.research_interests or 'not specified'}. Be concrete: how could they use this
paper, what follow-up project could it become)
{related}
Never invent numbers or citations the paper does not have."""


# ---------- teaching note: a long, step-by-step explainer, written only when asked ----------

def teaching_prompt(cfg: Config, d: dict, pdf: str | None, note_path=None) -> str:
    example = (f"Format example the reader likes (Read its first 120 lines for structure and tone only, "
               f"do not copy content): {cfg.teaching_example}\n"
               if cfg.teaching_example and cfg.teaching_example.exists() else "")
    deep = (f"An existing deep note: {note_path} (Read it; you may reuse its formulas and experiment summary, "
            f"but be plainer and more step-by-step)\n" if note_path else "")
    src = (f"Original PDF: {pdf} (Read the whole paper incl. experiments and appendix; for more than "
           f"10 pages use the pages parameter)" if pdf else "No local PDF: rely on the deep note.")
    return f"""Turn this paper into a teaching note for {cfg.reader_profile}: explained so a high-school student
could follow step by step and then explain the paper to someone else. Write in {cfg.note_language}.
Keep the English term the first time a technical term appears and explain it with an everyday analogy.

Paper: {d.get('title')} ({paper_ref(d)})
{src}
{deep}{example}
Structure (in this order, Markdown, no code fence around the whole thing, no preface or closing remarks):
# Teaching: <short name> (<one-line description>)
> Paper: authors. *Title*. Venue, year
## What this paper does (problem -> what was wrong before -> their approach -> headline numbers)
## Concept map (table: # | concept | paper section)
# Part 1: Concepts
## 1. ... (one section per concept: what it is, an analogy, how this paper uses it; start from prerequisites)
# Part 2: In depth
## Worked example (walk one example through the method end to end)
## Do the math (plug small numbers into each formula; skip if there are no formulas)
## How to read the main results table
## What each other experiment answers
## Critical reading (things you can verify vs. things that need judgement)
## Limitations and future work the authors admit
## Explaining it to others (30-second and 3-minute versions)
## The whole pipeline once more
## Self-check (5-8 questions; put answers in <details>)
## Relevance to my research (their interests: {cfg.research_interests or 'not specified'})

Every number must come from the paper; write "not stated in the paper" when unsure. Never invent citations."""


def teaching_body(cfg: Config, d: dict, pdf: str | None, note_path=None) -> str | None:
    try:
        body = claude(teaching_prompt(cfg, d, pdf, note_path), "Read", timeout=2700,
                      task="teaching", paper=d.get("title", ""))
        if cfg.convert_zh_cn_to_zh_tw:
            body = to_zh_tw(body)
        return body[body.find("#"):] if "#" in body and not body.lstrip().startswith("#") else body
    except LoginExpired:
        raise
    except Exception as e:  # noqa: BLE001 - the deep note still counts
        print(f"[teach] failed: {str(e)[:300]}")
        return None


def save_teaching(cfg: Config, note_path: pathlib.Path, d: dict, body: str | None):
    if not body:
        return None
    out = note_path.with_name(h(cfg, "teach_prefix") + note_path.name)
    fm = ("---\n" + f'title: "{h(cfg, "teach_label")}: {d.get("title", "").replace(chr(34), chr(39))}"\n'
          + f'main_note: "[[{note_path.stem}]]"\n'
          + f"created: {datetime.date.today().isoformat()}\nsource: paperflow teaching note\n---\n\n")
    out.write_text(fm + body.strip() + "\n", encoding="utf-8")
    return out


def add_teach_link(cfg: Config, note_path: pathlib.Path, teach: pathlib.Path) -> None:
    text = note_path.read_text(encoding="utf-8")
    if f"[[{teach.stem}|" in text:
        return
    pat = r"^(> \[" + re.escape(h(cfg, "open")) + r"\].*)$"
    new = re.sub(pat, lambda m: m.group(1) + f" · [[{teach.stem}|{h(cfg, 'teach')}]]", text, count=1, flags=re.M)
    note_path.write_text(new, encoding="utf-8")


class TeachJob:
    """Teaching notes are written only when asked (they cost about as much as the deep note).
    `teaching = "always"` starts at once; `"ask"` polls for a request file (written by the inbox window's
    "Also write a teaching note" button or `paperflow teach KEY`) and starts the moment it appears, reading the
    PDF in parallel with the deep note. A request that arrives after the deep note reuses the deep note."""

    def __init__(self, cfg: Config, key: str, d: dict, pdf: str | None):
        self.cfg, self.d, self.pdf = cfg, d, pdf
        self.req = request_file(cfg, key)
        self.pool, self.future, self.lock = ThreadPoolExecutor(1), None, threading.Lock()
        self.stop = threading.Event()
        if cfg.teaching == "always" and pdf:
            self.start()
        elif cfg.teaching == "ask" and pdf:
            threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        while not self.stop.wait(3):
            if self.req.exists():
                self.start()
                return

    def start(self, note_path=None):
        with self.lock:
            if self.future is None:
                print("[teach] writing the teaching note" + (" (from the PDF, alongside the deep note)"
                                                             if note_path is None else " (from the deep note)"))
                self.future = self.pool.submit(teaching_body, self.cfg, self.d, self.pdf, note_path)
            return self.future

    def result_for(self, note_path: pathlib.Path):
        self.stop.set()
        if self.cfg.teaching == "off" or (self.future is None and not self.req.exists()
                                          and self.cfg.teaching != "always"):
            return None
        body = self.start(note_path).result()
        self.req.unlink(missing_ok=True)
        return save_teaching(self.cfg, note_path, self.d, body)

    def cancel(self):
        self.stop.set()
        self.pool.shutdown(wait=False, cancel_futures=True)


def request_file(cfg: Config, key: str) -> pathlib.Path:
    return cfg.state_dir / "teach_request" / key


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
    claude(prompt, DPN_TOOLS, timeout=3600, task="deep note", paper=d.get("title", ""))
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


def finalize(cfg: Config, note, item: dict, topics: list[str], notes: list[str], zh_pdf, teach_job=None):
    """Language conversion, Zotero link, translated-PDF link, personal sections, optional teaching note.
    Returns (note path, teaching note path or None)."""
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
    extra = claude(personal_prompt(cfg, out, d, topics, notes), "Read", timeout=900,
                   task="personal sections", paper=d.get("title", ""))
    teach = teach_job.result_for(out) if teach_job else None
    marker = re.search(r"^" + re.escape(h(cfg, "mine")), text, flags=re.M)
    text = (text[: marker.start()] + extra + "\n\n" + text[marker.start():]) if marker \
        else text.rstrip() + "\n\n" + extra + "\n"
    out.write_text(text, encoding="utf-8")
    if out != note:
        note.unlink()
    if teach:
        add_teach_link(cfg, out, teach)
    return out, teach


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

"""Fix pdf2zh-next's Bing translator silently truncating long paragraphs.

pdf2zh-next (2.10.x) starts BingTranslator.do_translate with `text = text[:1000]` because Bing's free
endpoint takes at most 1000 characters. Every paragraph longer than that loses its tail: the translated PDF
shows the first half of the paragraph and then blank space. Papers are full of long paragraphs.

This module patches *your local install* of pdf2zh-next (it is AGPL-3.0 and run as a separate tool; nothing
is redistributed): long text is split at sentence boundaries into <= 950-character chunks, each chunk is
translated, and the results are joined. It also deletes the truncated translations from pdf2zh's cache,
otherwise the cache keeps serving half paragraphs.

paperflow calls ensure_patched() before every translation (an upgrade of pdf2zh-next overwrites the patch).
If bing.py no longer looks as expected it does nothing and says so.
Manual: `paperflow patch-pdf2zh`
"""
from __future__ import annotations

import os
import pathlib
import sqlite3

MARK = "# paperflow patch: translate long paragraphs in chunks"
OLD = """    def do_translate(self, text, rate_limit_params: dict = None):
        text = text[:1000]  # bing translate max length
"""
NEW = f"""    def do_translate(self, text, rate_limit_params: dict = None):
        {MARK} (was: text[:1000], which cut paragraphs off)
        if len(text) > 950:
            return "".join(self.do_translate(c, rate_limit_params) for c in _split_chunks(text))
"""
HELPER = f'''

{MARK}
def _split_chunks(text, limit=950):
    """Split at sentence ends into chunks <= limit; never inside <...> or {{...}} placeholders."""
    import re as _re
    chunks, cur = [], ""
    for s in _re.split(r"(?<=[.!?;:])\\s+", text):
        while len(s) > limit:
            cut = s.rfind(" ", 0, limit)
            while cut > 0 and (s.count("<", 0, cut) > s.count(">", 0, cut) or s.count("{{", 0, cut) > s.count("}}", 0, cut)):
                cut = s.rfind(" ", 0, cut)
            cut = cut if cut > 0 else limit
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(s[:cut])
            s = s[cut:].lstrip()
        if cur and len(cur) + 1 + len(s) > limit:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{{cur}} {{s}}" if cur else s
    if cur:
        chunks.append(cur)
    return chunks
'''
REL = pathlib.Path("pdf2zh_next") / "translator" / "translator_impl" / "bing.py"
CACHE = pathlib.Path.home() / ".cache" / "pdf2zh_next" / "cache.v1.db"


def tool_roots() -> list[pathlib.Path]:
    home = pathlib.Path.home()
    roots = []
    if os.environ.get("UV_TOOL_DIR"):
        roots.append(pathlib.Path(os.environ["UV_TOOL_DIR"]))
    if os.environ.get("APPDATA"):
        roots.append(pathlib.Path(os.environ["APPDATA"]) / "uv" / "tools")
    roots += [home / ".local" / "share" / "uv" / "tools", home / ".local" / "pipx" / "venvs",
              home / ".local" / "share" / "pipx" / "venvs", home / "pipx" / "venvs"]
    return [r for r in roots if r.exists()]


def find_bing() -> pathlib.Path | None:
    for root in tool_roots():
        for env in root.glob("pdf2zh*"):
            hits = list(env.glob("Lib/site-packages/" + REL.as_posix())) + list(env.glob("lib/python*/site-packages/" + REL.as_posix()))
            if hits:
                return hits[0]
    return None


def clear_truncated_cache() -> int:
    if not CACHE.exists():
        return 0
    con = sqlite3.connect(CACHE)
    try:
        n = con.execute("delete from _translationcache where translate_engine like '%bing%' "
                        "and length(original_text) > 1000").rowcount
        con.commit()
        return n
    except sqlite3.Error:
        return 0
    finally:
        con.close()


def ensure_patched(bing: pathlib.Path | None = None) -> bool:
    bing = bing or find_bing()
    if not bing:
        return False
    src = bing.read_text(encoding="utf-8")
    if MARK in src or "_split_chunks" in src or "text[:1000]" not in src:
        return True  # ours, another chunking patch, or fixed upstream
    if OLD not in src:
        print("[translate] pdf2zh's bing.py looks different (upgraded?); not patched, long paragraphs may be cut")
        return False
    bing.write_text(src.replace(OLD, NEW) + HELPER, encoding="utf-8")
    print(f"[translate] patched pdf2zh Bing long-paragraph truncation; cleared {clear_truncated_cache()} "
          "truncated cache entries")
    return True

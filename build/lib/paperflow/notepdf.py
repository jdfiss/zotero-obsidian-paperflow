"""Obsidian note (Markdown) -> PDF, e.g. to read the deep note / teaching note on a phone via Telegram.

markdown-it-py (MIT) renders HTML, KaTeX (MIT) typesets the math, and a local Chrome / Edge / Chromium in
headless mode prints the PDF. Handles Obsidian syntax: frontmatter removed, [[link|text]] -> text, ![[image]]
and relative images kept, > [!note] callouts, <details> answers expanded. No API key.

KaTeX is loaded from `notes.katex_dir` if set, else from the jsDelivr CDN (Chrome fetches it while printing).
Install: pip install "paperflow[pdf]"   (markdown-it-py, mdit-py-plugins)
"""
from __future__ import annotations

import html
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import urllib.parse

KATEX_CDN = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist"
CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]

CSS = """
@page { size: A4; margin: 16mm 14mm; }
body { font-family: -apple-system, "Segoe UI", "Microsoft JhengHei", "PingFang TC", "Noto Sans CJK TC", "Noto Sans", sans-serif; font-size: 11pt; line-height: 1.65; color: #222; }
h1 { font-size: 19pt; border-bottom: 2px solid #446; padding-bottom: 4px; }
h2 { font-size: 15pt; margin-top: 1.4em; border-bottom: 1px solid #ccd; padding-bottom: 2px; }
h3 { font-size: 12.5pt; margin-top: 1.1em; }
h1, h2, h3 { page-break-after: avoid; }
img { max-width: 100%; display: block; margin: 8px auto; page-break-inside: avoid; }
table { border-collapse: collapse; margin: 8px 0; font-size: 9.5pt; page-break-inside: auto; }
th, td { border: 1px solid #bbc; padding: 3px 6px; vertical-align: top; }
th { background: #eef0f6; }
code { background: #f2f2f5; padding: 0 3px; border-radius: 3px; font-size: 9.5pt; }
pre { background: #f6f6f9; padding: 8px; overflow-wrap: anywhere; white-space: pre-wrap; font-size: 9pt; }
blockquote { border-left: 4px solid #aab; margin: 8px 0; padding: 2px 10px; color: #444; background: #f8f8fb; }
.callout { border-left: 4px solid #5a7bd8; background: #f1f4fd; padding: 6px 10px; margin: 8px 0; }
.callout-title { font-weight: bold; color: #3a55a8; }
details { border: 1px solid #dde; padding: 4px 8px; margin: 4px 0; }
summary { font-weight: bold; }
.katex-display { overflow: hidden; }
.meta { color: #777; font-size: 9pt; }
"""


def obsidian_to_md(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)  # frontmatter
    text = re.sub(r"!\[\[([^\]|]+)(?:\|[^\]]*)?\]\]",
                  lambda m: f"![]({urllib.parse.quote(m.group(1))})" if re.search(r"\.(png|jpe?g|gif|svg|webp)$", m.group(1), re.I) else "",
                  text)  # ![[image]]; embedded PDFs etc. dropped
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)  # [[link|text]]
    text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: pathlib.Path(m.group(1)).stem, text)
    text = re.sub(r"\[([^\]]+)\]\((?:zotero|obsidian)://[^)]+\)", r"\1", text)  # app links do not open on a phone: keep the text
    return text


def callouts(html_text):
    """> [!note] title -> a coloured callout box"""
    return re.sub(r"<blockquote>\s*<p>\[!(\w+)\][+-]?\s*",
                  lambda m: f'<blockquote class="callout"><p><span class="callout-title">{m.group(1).upper()}</span> ',
                  html_text)


def find_chrome(explicit: str = "") -> str | None:
    if explicit and pathlib.Path(explicit).exists():
        return explicit
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    if os.environ.get("LOCALAPPDATA"):
        CHROME_CANDIDATES.append(os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "Application", "chrome.exe"))
    return next((c for c in CHROME_CANDIDATES if pathlib.Path(c).exists()), None)


def to_html(md_path: pathlib.Path, katex: str = KATEX_CDN) -> str:
    from markdown_it import MarkdownIt
    from mdit_py_plugins.dollarmath import dollarmath_plugin
    md = MarkdownIt("commonmark", {"html": True, "linkify": False}).enable("table").enable("strikethrough")
    md.use(dollarmath_plugin, allow_space=True, double_inline=True)
    body = md.render(obsidian_to_md(md_path.read_text(encoding="utf-8")))
    body = callouts(body).replace("<details>", "<details open>")
    base = md_path.parent.resolve().as_uri() + "/"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><base href="{base}">
<title>{html.escape(md_path.stem)}</title>
<link rel="stylesheet" href="{katex}/katex.min.css"><style>{CSS}</style>
<script src="{katex}/katex.min.js"></script></head><body>
{body}
<script>
document.querySelectorAll('.math').forEach(function (el) {{
  try {{ katex.render(el.textContent, el, {{displayMode: el.classList.contains('block'), throwOnError: false}}); }} catch (e) {{}}
}});
</script></body></html>"""


def md_to_pdf(md_path, out_pdf, chrome: str = "", katex_dir: str = "", timeout: int = 180) -> pathlib.Path:
    md_path, out_pdf = pathlib.Path(md_path), pathlib.Path(out_pdf)
    exe = find_chrome(chrome)
    if not exe:
        raise FileNotFoundError("Chrome / Edge / Chromium not found (set notes.chrome in paperflow.toml)")
    katex = pathlib.Path(katex_dir).resolve().as_uri() if katex_dir else KATEX_CDN
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        page = pathlib.Path(td) / "note.html"
        page.write_text(to_html(md_path, katex), encoding="utf-8")
        r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                            "--allow-file-access-from-files", f"--user-data-dir={pathlib.Path(td) / 'profile'}",
                            "--virtual-time-budget=15000", f"--print-to-pdf={out_pdf}", page.as_uri()],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if not out_pdf.exists() or out_pdf.stat().st_size < 1000:
        raise RuntimeError(f"no PDF produced (exit {r.returncode}): {r.stderr.strip()[-200:]}")
    return out_pdf

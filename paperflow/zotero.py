"""Read-only access to the Zotero desktop local API (Zotero 7+, Settings > Advanced > allow local API)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request

from .config import Config

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # local API must bypass proxies
COLOR_NAMES = {"#ffd400": "yellow", "#ff6666": "red", "#5fb236": "green", "#2ea8e5": "blue",
               "#a28ae5": "purple", "#e56eee": "magenta", "#f19837": "orange", "#aaaaaa": "gray"}
ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5})")


def _base(cfg: Config) -> str:
    return cfg.zotero_api.split("/api/")[0]


def is_running(cfg: Config) -> bool:
    try:
        OPENER.open(_base(cfg) + "/connector/ping", timeout=3).read()
        return True
    except OSError:
        return False


def ensure_running(cfg: Config, wait_s: int = 90) -> None:
    """Start Zotero (detached, so it outlives this process) if it is not running, then wait for the API."""
    if is_running(cfg):
        return
    if cfg.zotero_exe and cfg.zotero_exe.exists():
        flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED | NEW_PROCESS_GROUP
        subprocess.Popen([str(cfg.zotero_exe)], creationflags=flags, start_new_session=sys.platform != "win32")
    for _ in range(wait_s // 3):
        if is_running(cfg):
            return
        time.sleep(3)
    raise SystemExit("Zotero is not reachable at %s. Open Zotero and enable the local API." % _base(cfg))


def get(cfg: Config, path: str):
    with OPENER.open(cfg.zotero_api + path, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def get_all(cfg: Config, path: str) -> list:
    out, start = [], 0
    sep = "&" if "?" in path else "?"
    while True:
        page = get(cfg, f"{path}{sep}limit=100&start={start}")
        out += page
        if len(page) < 100:
            return out
        start += 100


def items_with_tag(cfg: Config, tag: str) -> list:
    return get_all(cfg, f"/items/top?tag={urllib.request.quote(tag)}")


def collections_map(cfg: Config) -> dict:
    return {c["key"]: c["data"]["name"] for c in get_all(cfg, "/collections")}


def arxiv_id(d: dict) -> str | None:
    text = " ".join([d.get("url", ""), d.get("extra", ""), d.get("archiveID", ""), d.get("DOI", "")])
    m = ARXIV_ID.search(text)
    return m.group(1) if m and "arxiv" in text.lower() else None


def paper_material(cfg: Config, item: dict) -> tuple[str | None, list[str]]:
    """Return (local PDF path or None, list of annotation/note lines)."""
    pdf, notes = None, []
    for child in get_all(cfg, f"/items/{item['key']}/children"):
        d = child["data"]
        if d.get("itemType") == "attachment" and d.get("contentType") == "application/pdf":
            href = child.get("links", {}).get("enclosure", {}).get("href", "")
            if href.startswith("file://"):
                p = urllib.request.url2pathname(href[len("file://"):])
                pdf = p.lstrip("\\") if re.match(r"^\\[A-Za-z]:", p) else p
            for a in get_all(cfg, f"/items/{child['key']}/children"):
                ad = a["data"]
                if ad.get("itemType") != "annotation":
                    continue
                color = COLOR_NAMES.get((ad.get("annotationColor") or "").lower(), "")
                line = f"- [p.{ad.get('annotationPageLabel', '?')}][{color}] {ad.get('annotationText', '').strip()}"
                if ad.get("annotationComment"):
                    line += f"\n  comment: {ad['annotationComment'].strip()}"
                notes.append(line)
        elif d.get("itemType") == "note":
            notes.append("- [Zotero note] " + re.sub(r"<[^>]+>", "", d.get("note", ""))[:2000])
    if not pdf:
        pdf = fetch_arxiv_pdf(cfg, item["data"])
    return pdf, notes


def fetch_arxiv_pdf(cfg: Config, d: dict) -> str | None:
    """Papers added by `discover` only carry a linked URL; download the arXiv PDF so it can be read and translated."""
    aid = arxiv_id(d)
    if not aid:
        return None
    out = cfg.downloads_dir / f"{aid}.pdf"
    if out.exists() and out.stat().st_size > 10_000:
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(f"https://arxiv.org/pdf/{aid}", headers={"User-Agent": "paperflow/0.1"})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = r.read()
    except OSError as e:
        print(f"arXiv PDF download failed: {e}")
        return None
    if not data.startswith(b"%PDF"):
        return None
    out.write_bytes(data)
    return str(out)


def add_arxiv(cfg: Config, aid: str, collection: str) -> None:
    """Add an arXiv paper with `zotero-cli` (ships with the zotero-mcp package; needs local write access)."""
    tags = json.dumps([cfg.tag_to_read, cfg.tag_auto], ensure_ascii=False)
    r = subprocess.run(["zotero-cli", "add", "url", f"https://arxiv.org/abs/{aid}", "-c", collection,
                        "--tags", tags, "--if-exists", "skip", "--attach-mode", "linked_url"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       env={**__import__("os").environ, "ZOTERO_LOCAL": "true"})
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])

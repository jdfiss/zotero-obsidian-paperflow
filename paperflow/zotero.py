"""Read-only access to the Zotero desktop local API (Zotero 7+, Settings > Advanced > allow local API)."""
from __future__ import annotations

import json
import pathlib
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


def find_zotero_exe(explicit=None):
    """paths.zotero_exe, else the usual install locations."""
    import os
    import shutil
    if explicit and pathlib.Path(explicit).exists():
        return pathlib.Path(explicit)
    cands = [pathlib.Path(os.environ.get(v, "")) / "Zotero" / "zotero.exe"
             for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(v)]
    cands += [pathlib.Path("/Applications/Zotero.app/Contents/MacOS/zotero"), pathlib.Path.home() / "Zotero" / "zotero"]
    hit = next((c for c in cands if c.exists()), None)
    return hit or (pathlib.Path(shutil.which("zotero")) if shutil.which("zotero") else None)


def launch(exe) -> None:
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED | NEW_PROCESS_GROUP
    subprocess.Popen([str(exe)], creationflags=flags, start_new_session=sys.platform != "win32")


def ensure_running(cfg: Config, wait_s: int = 90) -> None:
    """Start Zotero (detached, so it outlives this process) if it is not running, then wait for the API."""
    if is_running(cfg):
        return
    exe = find_zotero_exe(cfg.zotero_exe)
    if exe:
        launch(exe)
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


def read_collection_key(cfg: Config, cmap: dict | None = None) -> str | None:
    cmap = cmap if cmap is not None else collections_map(cfg)
    return next((k for k, n in cmap.items() if n.strip() == cfg.read_collection), None)


def trigger_items(cfg: Config, cmap: dict | None = None) -> list:
    """Items that should get notes: in the `read_collection` folder (save there with the Zotero Connector,
    or drag items into it) or tagged `tag_read`. De-duplicated, top-level only."""
    items = {i["key"]: i for i in items_with_tag(cfg, cfg.tag_read)}
    key = read_collection_key(cfg, cmap)
    if key:
        for i in get_all(cfg, f"/collections/{key}/items/top"):
            if i["data"].get("itemType") not in ("attachment", "note", "annotation") or \
                    i["data"].get("contentType") == "application/pdf":
                items.setdefault(i["key"], i)
    return list(items.values())


def zcli(*args: str) -> str:
    """zotero-cli from zotero-mcp (local write access must be enabled in `zotero-mcp setup`)."""
    r = subprocess.run(["zotero-cli", *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=120, env={**__import__("os").environ, "ZOTERO_LOCAL": "true", "PYTHONIOENCODING": "utf-8"})
    if r.returncode != 0:
        raise RuntimeError((r.stdout + r.stderr).strip()[-300:])
    return r.stdout


def guess_topic(cfg: Config, d: dict):
    """The topic whose keywords best match the title + abstract (None if nothing matches). Paused topics
    (`enabled = false`) still count: pausing only stops daily discovery."""
    text = (d.get("title", "") + " " + d.get("abstractNote", "")).lower()
    best, score = None, 0
    for t in cfg.topics:
        s = sum(text.count(k.lower()) * (3 if k.lower() in d.get("title", "").lower() else 1) for k in t.keywords)
        if s > score:
            best, score = t, s
    return best


def file_away(cfg: Config, item: dict, cmap: dict) -> None:
    """After the note is written: take the item out of `read_collection`, file it under the best-matching topic
    collection if it is in no other collection, and tag it `tag_read`."""
    if not cfg.move_out_after_notes:
        return
    try:
        key = read_collection_key(cfg, cmap)
        cols = item["data"].get("collections", [])
        args = ["collections", "manage", "--item-keys", item["key"]]
        if not [c for c in cols if c != key]:
            t = guess_topic(cfg, item["data"])
            name = t.target.split("/")[-1] if t else (cfg.fallback_collection or None)
            tkey = next((k for k, n in cmap.items() if n == name), None) if name else None
            if tkey:
                args += ["--add-to", tkey]
                print(f"[zotero] filed under '{name}'")
        if key and key in cols:
            args += ["--remove-from", key]
        if len(args) > 4:
            zcli(*args)
        zcli("batch", "--item-keys", item["key"], "--add-tags", cfg.tag_read,
             "--remove-tags", ",".join(dict.fromkeys([cfg.tag_to_read, *cfg.remove_tags_after_notes])))
        print(f"[zotero] moved out of '{cfg.read_collection}', tagged '{cfg.tag_read}'")
    except Exception as e:  # noqa: BLE001 - the note is written either way
        print(f"[zotero] could not file the item away (needs zotero-cli with local writes): {e}")


def dual_attachment_key(cfg: Config, item_key: str, prefix) -> str | None:
    """prefix: a string or a tuple of strings (str.startswith takes both)."""
    try:
        for c in get_all(cfg, f"/items/{item_key}/children"):
            d = c["data"]
            if d.get("itemType") == "attachment" and (d.get("filename") or d.get("title") or "").startswith(prefix):
                return c["key"]
    except Exception:  # noqa: BLE001
        pass
    return None


def arxiv_id(d: dict) -> str | None:
    text = " ".join([d.get("url", ""), d.get("extra", ""), d.get("archiveID", ""), d.get("DOI", "")])
    m = ARXIV_ID.search(text)
    return m.group(1) if m and "arxiv" in text.lower() else None


def paper_material(cfg: Config, item: dict) -> tuple[str | None, list[str]]:
    """Return (local PDF path or None, list of annotation/note lines)."""
    pdf, notes = None, []
    if item["data"].get("itemType") == "attachment":  # Zotero could not recognise it: the PDF is the item
        href = item.get("links", {}).get("enclosure", {}).get("href", "")
        if href.startswith("file://"):
            p = urllib.request.url2pathname(href[len("file://"):])
            return (p.lstrip("\\") if re.match(r"^\\[A-Za-z]:", p) else p), notes
    for child in get_all(cfg, f"/items/{item['key']}/children"):
        d = child["data"]
        if (d.get("filename") or d.get("title") or "").startswith("Bilingual - "):
            continue  # our own translated attachment is not the original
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


def add_arxiv(cfg: Config, aid: str, collection: str) -> str | None:
    """Add an arXiv paper with `zotero-cli` (ships with the zotero-mcp package; needs local write access)."""
    tags = json.dumps([cfg.tag_to_read, cfg.tag_auto], ensure_ascii=False)
    r = subprocess.run(["zotero-cli", "add", "url", f"https://arxiv.org/abs/{aid}", "-c", collection, "--create-collections",
                        "--tags", tags, "--if-exists", "skip", "--attach-mode", "linked_url"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       env={**__import__("os").environ, "ZOTERO_LOCAL": "true", "PYTHONIOENCODING": "utf-8"})
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    m = re.search(r"Item key: `([^`]+)`", r.stdout)
    return m.group(1) if m else None

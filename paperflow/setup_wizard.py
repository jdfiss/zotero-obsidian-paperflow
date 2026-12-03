"""`paperflow setup`: a few questions, then everything that can be set up automatically is.

Writes ~/.paperflow/paperflow.toml (or --config PATH), creates the Zotero collections it needs, points
DeepPaperNote at the notes folder if it is installed, offers to install the translator, then runs doctor.
Only Zotero and Claude Code are required; every other piece is optional and can be added later by
running setup again.
"""
from __future__ import annotations

import json
import locale
import os
import pathlib
import shutil
import subprocess
import time
import urllib.request

from . import config


def ask(q: str, default: str = "") -> str:
    a = input(f"{q}" + (f" [{default}]" if default else "") + ": ").strip()
    return a or default


def yes(q: str, default: bool = True) -> bool:
    a = input(f"{q} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not a else a.startswith("y")


def obsidian_vaults() -> list[pathlib.Path]:
    """Vaults Obsidian knows about, most recently opened first."""
    cands = [pathlib.Path(os.environ.get("APPDATA", "")) / "obsidian" / "obsidian.json",
             pathlib.Path.home() / "Library" / "Application Support" / "obsidian" / "obsidian.json",
             pathlib.Path.home() / ".config" / "obsidian" / "obsidian.json"]
    for f in cands:
        try:
            v = json.loads(f.read_text(encoding="utf-8")).get("vaults", {}).values()
            return [pathlib.Path(x["path"]) for x in sorted(v, key=lambda x: -x.get("ts", 0)) if x.get("path")]
        except (OSError, ValueError, AttributeError):
            continue
    return []


def zotero_up(api: str = "http://127.0.0.1:23119/api/users/0") -> bool:
    try:
        urllib.request.urlopen(api + "/collections?limit=1", timeout=5).read()
        return True
    except Exception:  # noqa: BLE001
        return False


def zotero_collections(api: str = "http://127.0.0.1:23119/api/users/0") -> set[str]:
    try:
        with urllib.request.urlopen(api + "/collections?limit=100&format=json", timeout=10) as r:
            return {c["data"]["name"] for c in json.loads(r.read())}
    except Exception:  # noqa: BLE001
        return set()


def create_collection(name: str) -> bool:
    if not shutil.which("zotero-cli"):
        return False
    r = subprocess.run(["zotero-cli", "collections", "create", name], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60,
                       env={**os.environ, "ZOTERO_LOCAL": "true", "PYTHONIOENCODING": "utf-8"})
    return r.returncode == 0


def toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)  # a JSON string is a valid TOML basic string


def render(a: dict) -> str:
    out = [
        "# Written by `paperflow setup`. Run setup again to change these, or edit by hand;",
        "# every other option and its default: paperflow/config.example.toml",
        "",
        "[paths]",
        f"notes_dir = {toml_str(a['notes_dir'])}",
    ] + ([f"zotero_exe = {toml_str(a['zotero_exe'])}"] if a.get("zotero_exe") else []) + [
        "",
        "[zotero]",
        f"read_collection = {toml_str(a['read_collection'])}",
        "",
        "[notes]",
        f"language = {toml_str(a['language'])}",
        f"research_interests = {toml_str(a['interests'])}",
        f"convert_zh_cn_to_zh_tw = {str(a['language'] == 'zh-TW').lower()}",
        'teaching = "ask"',
        "",
        "[translate]",
        f"enabled = {str(a['translate']).lower()}",
        f"lang_out = {toml_str(a['lang_out'])}",
        "",
        "[telegram]",
        f"enabled = {str(a['telegram']).lower()}",
        "# token and chat id come from the environment variables PAPERFLOW_TG_TOKEN and PAPERFLOW_TG_CHAT_ID",
        "",
        "[discover]",
    ]
    for t in a["topics"]:
        out += ["", "[[discover.topics]]", f"collection = {toml_str(t)}", f"keywords = [{toml_str(t)}]"]
    return "\n".join(out) + "\n"


def run(target: str | None = None) -> int:
    dst = pathlib.Path(target).expanduser() if target else config.default_config_path()
    print("paperflow setup: a few questions; press Enter to take the [default].\n")

    print("1/6 Zotero")
    from . import zotero
    exe = zotero.find_zotero_exe()
    if not zotero_up():
        if not exe:
            p = ask("  Zotero is not running and I could not find it. Path to zotero.exe (Enter = I'll open it)", "")
            exe = pathlib.Path(p.strip('"')) if p and pathlib.Path(p.strip('"')).exists() else None
        if exe:
            print(f"  starting {exe} ...")
            zotero.launch(exe)
            for _ in range(30):
                if zotero_up():
                    break
                time.sleep(2)
    while not zotero_up():
        print("  Zotero is not answering. Open Zotero 7+, then Settings -> Advanced -> tick\n"
              "  'Allow other applications on this computer to communicate with Zotero'.")
        if not yes("  Try again?"):
            return 1
    print("  OK, Zotero answers.\n")

    print("2/6 Where should notes go? (a folder inside your Obsidian vault)")
    vaults = obsidian_vaults()
    default = str(vaults[0] / "Papers") if vaults else str(pathlib.Path.home() / "Obsidian" / "Papers")
    notes_dir = ask("  Notes folder", default)
    while pathlib.Path(notes_dir).expanduser().is_file() or pathlib.Path(notes_dir).suffix.lower() in (".exe", ".md", ".pdf"):
        notes_dir = ask("  That looks like a file, not a folder. Notes folder", default)
    pathlib.Path(notes_dir).expanduser().mkdir(parents=True, exist_ok=True)

    print("\n3/6 Language and interests")
    zh = (locale.getlocale()[0] or "").lower().startswith(("chinese (traditional", "zh_tw", "zh-tw", "chinese_taiwan"))
    language = ask("  Note language (en / zh-TW / any language name)", "zh-TW" if zh else "en")
    interests = ask("  Your research interests, one line (used to say why a paper matters to you)", "")

    print("\n4/6 The Zotero collection that starts the flow")
    read_collection = ask("  Saving a paper into this collection starts it", "To read")
    have = zotero_collections()
    if read_collection not in have:
        if yes(f"  Create the collection '{read_collection}' in Zotero now?", True) and create_collection(read_collection):
            print(f"  created '{read_collection}' in Zotero")
        else:
            print(f"  -> please create a collection named '{read_collection}' in Zotero (right-click My Library)")

    print("\n5/6 Optional extras")
    translate = yes("  Side-by-side translated PDF (free, via pdf2zh-next + Bing)?", True)
    lang_out = "zh-TW"
    if translate:
        lang_out = ask("  Translate into", "zh-TW" if language in ("en", "") else language)
        if not shutil.which("pdf2zh_next") and not shutil.which("pdf2zh"):
            if shutil.which("uv") and yes("  pdf2zh-next is not installed. Install it now with uv (~1 GB)?", True):
                subprocess.run(["uv", "tool", "install", "--python", "3.12", "pdf2zh-next"])
            else:
                print("  -> later: uv tool install --python 3.12 pdf2zh-next")
    telegram = yes("  Send notes to your phone via a Telegram bot?", False)
    if telegram:
        print("  -> create a bot with @BotFather, then set the environment variables\n"
              "     PAPERFLOW_TG_TOKEN and PAPERFLOW_TG_CHAT_ID (never put them in the config file)")
    topics_in = ask("  Topics for daily new papers, comma-separated (empty = skip)", "")
    topics = [t.strip() for t in topics_in.split(",") if t.strip()]
    for t in topics:
        if t not in have and yes(f"  Create the collection '{t}' in Zotero?", True) and create_collection(t):
            print(f"  created '{t}' in Zotero")

    print("\n6/6 Deep notes")
    dpn = pathlib.Path.home() / ".deeppapernote" / "config.json"
    if dpn.exists():
        j = json.loads(dpn.read_text(encoding="utf-8"))
        nd = pathlib.Path(notes_dir).expanduser().resolve()
        vault = next((v for v in vaults if v.resolve() in nd.parents or v.resolve() == nd), nd.parent)
        want = {"obsidian_vault": str(vault), "papers_dir": nd.relative_to(vault.resolve()).as_posix()
                if vault.resolve() in nd.parents else nd.name}
        if {k: j.get(k) for k in want} != want and yes(f"  Point DeepPaperNote at {nd}?", True):
            j.update(want)
            dpn.write_text(json.dumps(j, ensure_ascii=False, indent=2), encoding="utf-8")
        print("  DeepPaperNote found: deep notes on.")
    else:
        print("  DeepPaperNote not installed: you get a quick note (~2 min). For deep notes (~10 min, formulas,\n"
              "  figures, critique) install the DeepPaperNote Claude Code plugin and run `paperflow setup` again.")

    std = zotero.find_zotero_exe()
    answers = dict(zotero_exe=str(exe) if exe and exe != std else "", notes_dir=notes_dir, language=language, interests=interests, read_collection=read_collection,
                   translate=translate, lang_out=lang_out, telegram=telegram, topics=topics)
    if dst.exists() and not yes(f"\n{dst} exists. Overwrite?", False):
        return 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(render(answers), encoding="utf-8")
    print(f"\nwrote {dst}\n")
    from .cli import doctor
    bad = doctor(config.load(str(dst)))
    print("\nNext: run `paperflow inbox`, then save a paper into "
          f"'{read_collection}' with the Zotero Connector (on the arXiv /abs/ page).")
    return bad

"""paperflow command line.

  paperflow doctor              check every dependency and say what to fix
  paperflow discover [--dry-run] [--days N]
  paperflow sync [--dry-run] [--redo ITEM_KEY]
  paperflow run                 what the desktop shortcut runs: start Zotero, discover once a day,
                                write notes for papers tagged read, send the optional Telegram summary
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import shutil
import sys

from . import __version__, config, discover, notify, sync, zotero
from .translate import find_pdf2zh


def _check(ok: bool, label: str, fix: str = "") -> bool:
    print(("  OK   " if ok else "  FAIL ") + label + ("" if ok or not fix else f"\n         fix: {fix}"))
    return ok


def doctor(cfg: config.Config) -> int:
    print(f"paperflow {__version__}  config: {cfg.source}")
    bad = 0
    bad += not _check(cfg.notes_dir.parent.exists(), f"notes_dir parent exists ({cfg.notes_dir})",
                      "point paths.notes_dir at a folder inside your Obsidian vault")
    bad += not _check(zotero.is_running(cfg), f"Zotero local API answers ({cfg.zotero_api})",
                      "open Zotero 7+; Settings > Advanced > tick 'Allow other applications ... local API'")
    bad += not _check(bool(shutil.which("claude")), "Claude Code CLI on PATH",
                      "npm install -g @anthropic-ai/claude-code, then run `claude` once to log in")
    bad += not _check(bool(shutil.which("zotero-cli")), "zotero-cli on PATH (needed by `discover`)",
                      "uv tool install zotero-mcp-server  (then: zotero-mcp setup, enable local writes)")
    if cfg.note_engine == "deeppapernote":
        dpn = pathlib.Path.home() / ".deeppapernote" / "config.json"
        ok = dpn.exists()
        _check(ok, "DeepPaperNote configured (~/.deeppapernote/config.json)",
               "claude plugin install deeppapernote (see README); otherwise set notes.engine = \"quick\"")
        if ok:
            c = json.loads(dpn.read_text(encoding="utf-8"))
            target = pathlib.Path(c.get("obsidian_vault", "")) / c.get("papers_dir", "")
            same = target.resolve() == cfg.notes_dir.resolve()
            bad += not _check(same, f"DeepPaperNote writes into notes_dir ({target})",
                              "make obsidian_vault + papers_dir in ~/.deeppapernote/config.json equal notes_dir")
        else:
            bad += 1
    if cfg.translate_enabled:
        bad += not _check(bool(find_pdf2zh(cfg)), "pdf2zh-next installed (translation)",
                          "uv tool install --python 3.12 pdf2zh-next, or set translate.enabled = false")
    if cfg.convert_zh_cn_to_zh_tw:
        try:
            import opencc  # noqa: F401
            _check(True, "opencc installed")
        except ImportError:
            bad += not _check(False, "opencc installed", "pip install opencc-python-reimplemented")
    print("all good" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def run_all(cfg: config.Config) -> int:
    zotero.ensure_running(cfg)
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    stamp = cfg.state_dir / "last_discover_date.txt"
    today = datetime.date.today().isoformat()
    disc = None
    if not stamp.exists() or stamp.read_text(encoding="utf-8").strip() != today:
        disc = discover.run(cfg)
        stamp.write_text(today, encoding="utf-8")
    else:
        print("[run] already discovered today, skipping")
    rc, rep = 0, None
    try:
        rep = sync.run(cfg)
    except SystemExit as e:
        rc = int(e.code or 1)
        rep = json.loads((cfg.state_dir / "last_sync.json").read_text(encoding="utf-8"))
    if disc is not None or (rep and (rep.get("done") or rep.get("error"))):
        notify.send(cfg, notify.message(disc, rep))
    return rc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="paperflow", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", help="path to paperflow.toml")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    p = sub.add_parser("discover")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--days", type=int)
    p = sub.add_parser("sync")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--redo")
    sub.add_parser("run")
    sub.add_parser("init", help="write a starter paperflow.toml in the current folder")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

    if a.cmd == "init":
        dst = pathlib.Path.cwd() / "paperflow.toml"
        if dst.exists():
            print(f"{dst} already exists")
            return 1
        src = pathlib.Path(__file__).with_name("config.example.toml")
        shutil.copy(src, dst)
        print(f"wrote {dst}; edit paths.notes_dir and [discover.topics], then run: paperflow doctor")
        return 0
    cfg = config.load(a.config)
    if a.cmd == "doctor":
        return doctor(cfg)
    if a.cmd == "discover":
        zotero.ensure_running(cfg)
        discover.run(cfg, dry_run=a.dry_run, days=a.days)
        return 0
    if a.cmd == "sync":
        zotero.ensure_running(cfg)
        sync.run(cfg, dry_run=a.dry_run, redo=a.redo)
        return 0
    return run_all(cfg)


if __name__ == "__main__":
    sys.exit(main())

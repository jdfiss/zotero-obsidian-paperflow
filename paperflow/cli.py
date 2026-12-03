"""paperflow command line. Start with `paperflow setup`, then keep `paperflow inbox` open.

  paperflow setup               a few questions; writes the config and sets up what it can
  paperflow inbox               the always-on window (drag PDFs in, watches Zotero "To read")
  paperflow doctor              check every dependency and say what to fix

Advanced:
  paperflow discover [--dry-run] [--days N]
  paperflow sync [--dry-run] [--redo ITEM_KEY]
  paperflow run                 start Zotero, discover once a day, write notes, send the Telegram summary
  paperflow teach ITEM_KEY      add a teaching note to a paper that already has a note
  paperflow usage               how much Claude each step used (from the usage log)
  paperflow patch-pdf2zh        fix pdf2zh-next's Bing translator cutting long paragraphs (automatic too)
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
    zcli = bool(shutil.which("zotero-cli"))
    need_zcli = any(t.enabled for t in cfg.topics)
    if zcli or need_zcli:
        bad += not _check(zcli, "zotero-cli on PATH (daily papers, attaching translations, filing papers)",
                          "uv tool install zotero-mcp-server  (then: zotero-mcp setup, enable local writes)")
    else:
        print("  --   zotero-cli not installed (optional: attaches translations in Zotero, files papers away)")
    if not config.use_dpn(cfg):
        print("  --   DeepPaperNote not set up: quick notes (optional: deep notes, see README)")
    if config.use_dpn(cfg):
        dpn = pathlib.Path.home() / ".deeppapernote" / "config.json"
        ok = dpn.exists()
        _check(ok, "DeepPaperNote configured (~/.deeppapernote/config.json)",
               "install the DeepPaperNote plugin (see README), or set notes.engine = \"quick\"")
        if ok:
            c = json.loads(dpn.read_text(encoding="utf-8"))
            target = pathlib.Path(c.get("obsidian_vault", "")) / c.get("papers_dir", "")
            same = target.resolve() == cfg.notes_dir.resolve()
            bad += not _check(same, f"DeepPaperNote writes into notes_dir ({target})",
                              "run `paperflow setup` again (it fixes this), or edit ~/.deeppapernote/config.json")
        else:
            bad += 1
    try:
        has_read = bool(zotero.read_collection_key(cfg))
    except OSError:
        has_read = False
    bad += not _check(has_read, f"Zotero collection '{cfg.read_collection}' exists (saving into it starts the flow)",
           f"in Zotero: My Library > right-click > New Collection... > '{cfg.read_collection}' (tagging '{cfg.tag_read}' also works)")
    if cfg.translate_enabled:
        ok = bool(find_pdf2zh(cfg))
        bad += not _check(ok, "pdf2zh-next installed (translation)",
                          "uv tool install --python 3.12 pdf2zh-next, or set translate.enabled = false")
        if ok and cfg.translate_engine == "bing" and cfg.patch_bing:
            from .pdf2zh_patch import ensure_patched, find_bing
            bad += not _check(bool(find_bing()) and ensure_patched(), "pdf2zh Bing long-paragraph fix applied",
                   "run `paperflow patch-pdf2zh`; if it cannot find bing.py, long paragraphs may be cut off")
    if cfg.telegram_enabled and cfg.send_note_pdfs:
        from .notepdf import find_chrome
        try:
            import markdown_it  # noqa: F401
            import mdit_py_plugins  # noqa: F401
            mdok = True
        except ImportError:
            mdok = False
        _check(mdok, "markdown-it-py installed (notes as PDF)", 'pip install "paperflow[pdf]"')
        _check(bool(find_chrome(cfg.chrome)), "Chrome / Edge / Chromium found (notes as PDF)",
               "install Chrome, or set notes.chrome in paperflow.toml")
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
    err = (rep or {}).get("error")
    if disc is None and not (rep or {}).get("done") and err and notify.repeated_error(cfg, err):
        print("[run] same error already reported recently; not re-sending to Telegram")
    elif disc is not None or (rep and (rep.get("done") or rep.get("error"))):
        notify.send(cfg, notify.message(disc, rep, cfg))
    return rc


def usage(cfg: config.Config) -> int:
    log = cfg.logs_dir / "claude_usage.jsonl"
    if not log.exists():
        print(f"no usage recorded yet ({log})")
        return 0
    rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    agg: dict[str, list] = {}
    for r in rows:
        a = agg.setdefault(r["task"], [0, 0.0, 0.0, 0, 0])
        a[0] += 1; a[1] += r.get("cost_usd") or 0; a[2] += r.get("minutes") or 0
        a[3] += r.get("input_tokens") or 0; a[4] += r.get("output_tokens") or 0
    print(f"{'step':<18}{'runs':>5}{'avg $':>9}{'avg min':>9}{'avg in tok':>13}{'avg out tok':>13}")
    for task, (n, c, m, i, o) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
        print(f"{task:<18}{n:>5}{c / n:>9.2f}{m / n:>9.1f}{i // n:>13,}{o // n:>13,}")
    print("$ = Claude Code's API-price estimate; on a subscription this is quota, not money.")
    return 0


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
    sub.add_parser("inbox")
    p = sub.add_parser("teach")
    p.add_argument("key")
    sub.add_parser("usage")
    sub.add_parser("patch-pdf2zh")
    sub.add_parser("setup", help="answer a few questions; writes ~/.paperflow/paperflow.toml and sets things up")
    sub.add_parser("init", help="write the full example paperflow.toml in the current folder (advanced)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)

    if a.cmd == "setup":
        from . import setup_wizard
        return setup_wizard.run(a.config)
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
    if a.cmd == "inbox":
        from . import inbox
        return inbox.main(cfg)
    if a.cmd == "teach":
        zotero.ensure_running(cfg)
        return 0 if sync.teach_only(cfg, a.key).get("teach_path") else 1
    if a.cmd == "usage":
        return usage(cfg)
    if a.cmd == "patch-pdf2zh":
        from .pdf2zh_patch import ensure_patched, find_bing
        b = find_bing()
        print(f"bing.py: {b or 'not found'}")
        return 0 if b and ensure_patched(b) else 1
    return run_all(cfg)


if __name__ == "__main__":
    sys.exit(main())

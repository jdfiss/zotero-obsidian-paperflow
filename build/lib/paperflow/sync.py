"""Papers in the Zotero "To read" folder (or tagged `tag_read`) -> Obsidian note, translation, teaching note.

Per paper, in parallel:
  translation thread : first pages side by side (~3 min, opens in the inbox window) -> whole paper,
                       side-by-side PDF attached back to Zotero
  main thread        : DeepPaperNote deep note (or the quick note) -> your highlights, relevance, related topics
  teaching note      : only when asked (inbox button / `paperflow teach KEY` / notes.teaching = "always");
                       starts the moment it is asked, alongside the deep note
Then: the item leaves "To read", the notes go to Telegram as PDFs, and a report lands in state_dir.
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib

from . import notes as N
from . import config, notify, progress, zotero
from .config import Config
from .translate import TranslationJob

_LOCK = None


def take_lock(cfg: Config) -> bool:
    """Only one sync at a time (the inbox window and a manual run must not write the same paper twice)."""
    global _LOCK
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    _LOCK = open(cfg.state_dir / "sync.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(_LOCK.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(_LOCK.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def send_note_pdfs(cfg: Config, title: str, deep: pathlib.Path | None, teach: pathlib.Path | None) -> None:
    """Deep note and teaching note as PDFs to Telegram (read them on your phone)."""
    if not (cfg.send_note_pdfs and cfg.telegram_enabled):
        return
    from .notepdf import md_to_pdf
    for md, label in ((deep, N.h(cfg, "deep")), (teach, N.h(cfg, "teach_label"))):
        if not md:
            continue
        out = cfg.state_dir / "translated" / f"{label}_{N.safe_name(title)[:60]}.pdf"
        try:
            md_to_pdf(md, out, chrome=cfg.chrome, katex_dir=cfg.katex_dir)
            ok = notify.send_document(cfg, out, f"{label}: {title}")
            print(f"[telegram] {label} PDF", "sent" if ok else "not sent")
        except Exception as e:  # noqa: BLE001
            print(f"[telegram] {label} PDF failed: {str(e)[:200]}")
        finally:
            out.unlink(missing_ok=True)


def run(cfg: Config, dry_run: bool = False, redo: str | None = None) -> dict:
    state_file = cfg.state_dir / "synced.json"
    report_file = cfg.state_dir / "last_sync.json"
    N.USAGE_LOG = cfg.logs_dir / "claude_usage.jsonl"
    if not dry_run and not take_lock(cfg):
        print("[sync] another sync is running; skipping")
        return {"done": [], "error": None}
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    cmap = zotero.collections_map(cfg)
    items = zotero.trigger_items(cfg, cmap)
    if redo:
        state.pop(redo, None)
        items = [i for i in items if i["key"] == redo] or [zotero.get(cfg, f"/items/{redo}")]
    todo = [i for i in items if i["key"] not in state]
    if not zotero.read_collection_key(cfg, cmap):
        print(f"[sync] tip: create a Zotero collection named '{cfg.read_collection}'; saving a paper into it "
              "(Zotero Connector or drag) starts the whole flow")
    print(f"[sync] {len(items)} item(s) to read, {len(todo)} need a note")
    report = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "done": [], "error": None}
    if dry_run:
        for i in todo:
            print("  -", i["key"], i["data"].get("title"))
        return report

    cfg.notes_dir.mkdir(parents=True, exist_ok=True)

    def save():
        report_file.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    save()
    read_key = zotero.read_collection_key(cfg, cmap)
    prog = progress.start(cfg, "paperflow: notes", len(todo)) if todo else None
    for n, item in enumerate(todo, 1):
        d = item["data"]
        title = d.get("title", item["key"])
        topics = [cmap.get(k, k) for k in d.get("collections", []) if k != read_key]
        print(f"[sync] {n}/{len(todo)} {title[:70]}")
        if n > 1:
            prog.step(current=title[:60])
        teach_job = None
        try:
            pdf, ann = zotero.paper_material(cfg, item)
            tr = TranslationJob(cfg, item, pdf)
            teach_job = N.TeachJob(cfg, item["key"], d, pdf)
            how, teach = cfg.note_engine, None
            try:
                if not config.use_dpn(cfg):
                    raise RuntimeError("quick engine selected")
                note = N.run_dpn(cfg, d, pdf)
                stem = note.name.removesuffix(".md").removesuffix(".zh-CN")
                zh_pdf = tr.join(note.with_name(f"{stem}.{cfg.translate_lang_out}.pdf"))
                path, teach = N.finalize(cfg, note, item, topics, ann, zh_pdf, teach_job)
            except N.LoginExpired:
                raise
            except Exception as e:  # noqa: BLE001 - fall back to the quick note
                if config.use_dpn(cfg):
                    print(f"[sync] DeepPaperNote failed, writing a quick note instead: {e}")
                how = "quick"
                path = N.write_quick(cfg, item, topics, N.claude(N.quick_prompt(cfg, d, topics, pdf, ann), "Read",
                                                                 timeout=900, task="quick note", paper=title))
                zh_pdf = tr.join(path.with_name(f"{path.stem}.{cfg.translate_lang_out}.pdf"))
                teach = teach_job.result_for(path)
                if teach:
                    N.add_teach_link(cfg, path, teach)
        except N.LoginExpired as e:
            if teach_job:
                teach_job.cancel()
            report["error"] = str(e)
            save()
            print("[sync] !!", e)
            raise SystemExit(2)
        except Exception as e:
            report["error"] = f"{title[:60]}: {str(e)[:150]}"
            save()
            raise
        teach_job.cancel()
        state[item["key"]] = {"note": str(path), "how": how, "translated_pdf": str(zh_pdf or ""),
                              "teach": str(teach or ""), "at": datetime.datetime.now().isoformat(timespec="seconds")}
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        zotero.file_away(cfg, item, cmap)
        send_note_pdfs(cfg, title, path, teach)
        report["done"].append({"title": title, "how": how, "translated_pdf": bool(zh_pdf), "note": str(path),
                               "teach": bool(teach), "teach_path": str(teach or ""), "key": item["key"]})
        save()
        print(f"[sync] wrote {path}")
    if prog:
        prog.step(current="done")
        prog.finish()
    return report


def teach_only(cfg: Config, key: str) -> dict:
    """`paperflow teach KEY`: add a teaching note to a paper whose deep note already exists."""
    N.USAGE_LOG = cfg.logs_dir / "claude_usage.jsonl"
    state_file = cfg.state_dir / "synced.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    rep = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "key": key, "teach_path": "", "error": None}
    try:
        rec = state.get(key)
        if not rec or not pathlib.Path(rec["note"]).exists():
            raise RuntimeError("this paper has no note yet; wait for it to finish")
        item = zotero.get(cfg, f"/items/{key}")
        d, note = item["data"], pathlib.Path(rec["note"])
        rep["title"] = d.get("title", key)
        teach = note.with_name(N.h(cfg, "teach_prefix") + note.name)
        if not teach.exists():
            pdf, _ = zotero.paper_material(cfg, item)
            teach = N.save_teaching(cfg, note, d, N.teaching_body(cfg, d, pdf, note))
            if not teach:
                raise RuntimeError("the teaching note failed; see the log")
        N.add_teach_link(cfg, note, teach)
        rec["teach"] = str(teach)
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        rep["teach_path"] = str(teach)
        send_note_pdfs(cfg, d.get("title", key), None, teach)
        print(f"[teach] wrote {teach}")
    except N.LoginExpired as e:
        rep["error"] = str(e)
    except Exception as e:  # noqa: BLE001
        rep["error"] = str(e)[:300]
        print("[teach] !!", e)
    finally:
        N.request_file(cfg, key).unlink(missing_ok=True)
        (cfg.state_dir / "last_teach.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
    return rep

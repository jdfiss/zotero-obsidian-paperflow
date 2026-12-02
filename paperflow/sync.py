"""Every Zotero item tagged `tag_read` that has no note yet -> Obsidian note (+ translated PDF)."""
from __future__ import annotations

import datetime
import json

from . import notes as N
from . import zotero
from .config import Config
from .translate import translate


def run(cfg: Config, dry_run: bool = False, redo: str | None = None) -> dict:
    state_file = cfg.state_dir / "synced.json"
    report_file = cfg.state_dir / "last_sync.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    items = zotero.items_with_tag(cfg, cfg.tag_read)
    if redo:
        state.pop(redo, None)
        items = [i for i in items if i["key"] == redo] or [zotero.get(cfg, f"/items/{redo}")]
    todo = [i for i in items if i["key"] not in state]
    print(f"[sync] {len(items)} item(s) tagged '{cfg.tag_read}', {len(todo)} need a note")
    report = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "done": [], "error": None}
    if dry_run:
        for i in todo:
            print("  -", i["key"], i["data"].get("title"))
        return report

    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    cfg.notes_dir.mkdir(parents=True, exist_ok=True)

    def save():
        report_file.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    save()
    cmap = zotero.collections_map(cfg) if todo else {}
    for n, item in enumerate(todo, 1):
        d = item["data"]
        title = d.get("title", item["key"])
        topics = [cmap.get(k, k) for k in d.get("collections", [])]
        print(f"[sync] {n}/{len(todo)} {title[:70]}")
        try:
            pdf, ann = zotero.paper_material(cfg, item)
            how, zh_pdf = cfg.note_engine, None
            try:
                if cfg.note_engine != "deeppapernote":
                    raise RuntimeError("quick engine selected")
                note = N.run_dpn(cfg, d, pdf)
                stem = note.name.removesuffix(".md").removesuffix(".zh-CN")
                zh_pdf = translate(cfg, pdf, note.with_name(f"{stem}.{cfg.translate_lang_out}.pdf"))
                path = N.finalize(cfg, note, item, topics, ann, zh_pdf)
            except N.LoginExpired:
                raise
            except Exception as e:  # noqa: BLE001 - fall back to the quick note
                if cfg.note_engine == "deeppapernote":
                    print(f"[sync] DeepPaperNote failed, writing a quick note instead: {e}")
                how = "quick"
                path = N.write_quick(cfg, item, topics, N.claude(N.quick_prompt(cfg, d, topics, pdf, ann),
                                                                 "Read", timeout=900))
                zh_pdf = translate(cfg, pdf, path.with_name(f"{path.stem}.{cfg.translate_lang_out}.pdf"))
        except N.LoginExpired as e:
            report["error"] = str(e)
            save()
            print("[sync] !!", e)
            raise SystemExit(2)
        except Exception as e:
            report["error"] = f"{title[:60]}: {str(e)[:150]}"
            save()
            raise
        state[item["key"]] = {"note": str(path), "how": how, "translated_pdf": str(zh_pdf or ""),
                              "at": datetime.datetime.now().isoformat(timespec="seconds")}
        state_file.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        report["done"].append({"title": title, "how": how, "translated_pdf": bool(zh_pdf), "note": str(path)})
        save()
        print(f"[sync] wrote {path}")
    return report

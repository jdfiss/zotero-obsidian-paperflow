"""Translate a paper PDF with pdf2zh-next (PDFMathTranslate-next, AGPL-3.0).

pdf2zh-next is NOT bundled or imported: install it yourself as a separate tool
(`uv tool install --python 3.12 pdf2zh-next`) and paperflow only runs its command line.
The default engine `bing` needs no key. Google's free endpoint tends to answer 429 for automated use.

Flow when a paper starts (TranslationJob, a background thread):
  1. first `preview_pages` pages only -> side-by-side PDF in ~3 minutes, so you can start reading
     (state_dir/ready.json tells the inbox window to open it)
  2. the whole paper (already-translated paragraphs come from pdf2zh's cache) -> translated PDF next to the
     note + side-by-side PDF attached back to the Zotero item ("Bilingual - <title>.pdf")
"""
from __future__ import annotations

import datetime
import json
import os
import pathlib
import shutil
import subprocess
import threading

from .config import Config

DUAL_PREFIX = "Bilingual - "


def find_pdf2zh(cfg: Config) -> str | None:
    if cfg.pdf2zh:
        return cfg.pdf2zh if pathlib.Path(cfg.pdf2zh).exists() else None
    for name in ("pdf2zh_next", "pdf2zh-next"):
        p = shutil.which(name)
        if p:
            return p
    p = pathlib.Path.home() / ".local" / "bin" / "pdf2zh_next.exe"
    return str(p) if p.exists() else None


def _pdf2zh(cfg: Config, exe: str, pdf: str, outdir: pathlib.Path, extra: list[str], timeout: int):
    return subprocess.run([exe, pdf, f"--{cfg.translate_engine}", "--lang-in", cfg.translate_lang_in,
                           "--lang-out", cfg.translate_lang_out, "--output", str(outdir), *extra],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def prepare(cfg: Config) -> str | None:
    exe = find_pdf2zh(cfg)
    if exe and cfg.patch_bing and cfg.translate_engine == "bing":
        try:
            from .pdf2zh_patch import ensure_patched
            ensure_patched()
        except Exception as e:  # noqa: BLE001
            print(f"[translate] patch check failed: {e}")
    return exe


def page_count(pdf: str) -> int | None:
    try:
        import pymupdf  # optional
        return pymupdf.open(pdf).page_count
    except Exception:  # noqa: BLE001
        return None


def preview(cfg: Config, pdf: str, out_pdf: pathlib.Path) -> pathlib.Path | None:
    """Side-by-side PDF with only the first pages translated (the rest stay in English)."""
    exe = prepare(cfg)
    n = cfg.preview_pages
    if not exe or n <= 0 or (page_count(pdf) or 99) <= n + 1:
        return None
    tmp = out_pdf.parent / f"_paperflow_preview_{out_pdf.stem[:20]}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        _pdf2zh(cfg, exe, pdf, tmp, ["--pages", f"1-{n}", "--no-mono"], timeout=900)
        dual = sorted(tmp.glob("*.dual.pdf"))
        if not dual:
            return None
        dual[-1].replace(out_pdf)
        return out_pdf
    except (subprocess.TimeoutExpired, OSError) as e:
        print(f"[translate] preview failed: {e}")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def attach_dual(cfg: Config, item_key: str, dual_pdf: pathlib.Path, title: str) -> bool:
    """Attach the side-by-side PDF to the Zotero item with zotero-cli (needs zotero-mcp local writes)."""
    from .notes import safe_name
    if not shutil.which("zotero-cli"):
        return False
    from .i18n import t
    name = safe_name(f"{t(cfg, 'dual_prefix')}{title}")[:120] + ".pdf"
    r = subprocess.run(["zotero-cli", "attach", item_key, "--file", str(dual_pdf), "--filename", name],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "ZOTERO_LOCAL": "true", "PYTHONIOENCODING": "utf-8"})
    ok = r.returncode == 0 and "attached" in r.stdout.lower()
    if not ok:
        print("[translate] could not attach the bilingual PDF to Zotero:", (r.stdout + r.stderr).strip()[-300:])
    return ok


def translate(cfg: Config, pdf: str | None, out_pdf: pathlib.Path, item_key: str | None = None,
              title: str = "") -> pathlib.Path | None:
    """Whole paper. Translated-only PDF -> out_pdf; side-by-side PDF attached to Zotero when enabled."""
    if not cfg.translate_enabled or not pdf:
        return None
    if out_pdf.exists():
        return out_pdf
    exe = prepare(cfg)
    if not exe:
        print("[translate] pdf2zh-next not found; skipping (see README > Translation)")
        return None
    want_dual = cfg.dual and cfg.attach_dual and item_key
    tmp = out_pdf.parent / f"_paperflow_tmp_{out_pdf.stem[:20]}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        r = _pdf2zh(cfg, exe, pdf, tmp, [] if want_dual else ["--no-dual"], timeout=3600)
        mono = sorted(tmp.glob("*.mono.pdf")) or sorted(f for f in tmp.glob("*.pdf") if not f.name.endswith(".dual.pdf"))
        dual = sorted(tmp.glob("*.dual.pdf"))
        if dual and want_dual:
            attach_dual(cfg, item_key, dual[-1], title)
        if not mono:
            err = [ln.strip() for ln in (r.stdout + r.stderr).splitlines() if "error" in ln.lower()]
            print(f"[translate] failed (exit {r.returncode}): {' | '.join(err[-3:])[:500]}")
            return None
        out_pdf.parent.mkdir(parents=True, exist_ok=True)
        mono[-1].replace(out_pdf)
        return out_pdf
    except (subprocess.TimeoutExpired, OSError) as e:
        print(f"[translate] failed: {e}")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def emit_ready(cfg: Config, **kw) -> None:
    """For the inbox window: the preview is ready / the bilingual PDF is attached -> open it."""
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    (cfg.state_dir / "ready.json").write_text(json.dumps(
        {"at": datetime.datetime.now().isoformat(timespec="seconds"), **kw}, ensure_ascii=False), encoding="utf-8")


class TranslationJob:
    """Starts as soon as a paper starts, in parallel with the note. join() -> translated PDF path or None."""

    def __init__(self, cfg: Config, item: dict, pdf: str | None):
        self.cfg, self.pdf = cfg, pdf
        self.key, self.title = item["key"], item["data"].get("title", "")
        work = cfg.state_dir / "translated"
        work.mkdir(parents=True, exist_ok=True)
        self.out = work / f"{self.key}.{cfg.translate_lang_out}.pdf"
        self.preview_out = work / f"{self.key}.first-pages.pdf"
        self.result: pathlib.Path | None = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        if cfg.translate_enabled and pdf:
            self.thread.start()

    def _run(self):
        if preview(self.cfg, self.pdf, self.preview_out):
            emit_ready(self.cfg, key=self.key, title=self.title, preview=str(self.preview_out))
        self.result = translate(self.cfg, self.pdf, self.out, self.key, self.title)
        emit_ready(self.cfg, key=self.key, title=self.title, full=True)

    def join(self, target: pathlib.Path) -> pathlib.Path | None:
        """Wait, then move the translated PDF next to the note (target)."""
        if not self.thread.is_alive() and self.result is None and not self.out.exists():
            return None
        self.thread.join()
        if self.out.exists() and not target.exists():
            self.out.replace(target)
        return target if target.exists() else None

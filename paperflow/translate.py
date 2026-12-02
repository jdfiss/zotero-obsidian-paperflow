"""Translate a paper PDF with pdf2zh-next (PDFMathTranslate-next, AGPL-3.0).

pdf2zh-next is NOT bundled or imported: install it yourself as a separate tool
(`uv tool install --python 3.12 pdf2zh-next`) and paperflow only runs its command line.
The default engine `bing` needs no key. Google's free endpoint tends to answer 429 for automated use.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess

from .config import Config


def find_pdf2zh(cfg: Config) -> str | None:
    if cfg.pdf2zh:
        return cfg.pdf2zh if pathlib.Path(cfg.pdf2zh).exists() else None
    for name in ("pdf2zh_next", "pdf2zh-next"):
        p = shutil.which(name)
        if p:
            return p
    p = pathlib.Path.home() / ".local" / "bin" / "pdf2zh_next.exe"
    return str(p) if p.exists() else None


def translate(cfg: Config, pdf: str | None, out_pdf: pathlib.Path) -> pathlib.Path | None:
    if not cfg.translate_enabled or not pdf:
        return None
    if out_pdf.exists():
        return out_pdf
    exe = find_pdf2zh(cfg)
    if not exe:
        print("[translate] pdf2zh-next not found; skipping (see README > Optional: translation)")
        return None
    tmp = out_pdf.parent / "_paperflow_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([exe, pdf, f"--{cfg.translate_engine}", "--lang-in", cfg.translate_lang_in,
                            "--lang-out", cfg.translate_lang_out, "--no-dual", "--output", str(tmp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        outs = sorted(tmp.glob("*.pdf"), key=lambda f: f.stat().st_mtime)
        if not outs:
            err = [ln.strip() for ln in (r.stdout + r.stderr).splitlines() if "error" in ln.lower()]
            print(f"[translate] failed (exit {r.returncode}): {' | '.join(err[-3:])[:500]}")
            return None
        outs[-1].replace(out_pdf)
        return out_pdf
    except (subprocess.TimeoutExpired, OSError) as e:
        print(f"[translate] failed: {e}")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

"""`paperflow inbox`: a small always-on window. Keep it open and papers flow by themselves.

Two ways in, both end in Zotero:
  Read now  -> Zotero collection `read_collection` ("To read") -> notes + translation start immediately
  Just save -> the collection you pick + `tag_to_read`, nothing runs
1. Drag PDFs onto the window (or "Choose files..."), pick Read now / Just save.
2. Or drop PDFs into the inbox folder's `read-now/` or `just-save/` subfolder; they are imported within 5 s
   and moved to `_imported/`.
3. Every 10 s it checks Zotero's "To read" collection, so saving a paper there with the Zotero Connector
   (browser button -> pick "To read") or dragging an item there inside Zotero also starts the flow.
4. On open it runs `paperflow run` once (daily discovery + notes + Telegram summary).
While a paper runs it pops up: "first pages translated, start reading" (with an "Also write a teaching note"
button) -> the bilingual PDF opens in Zotero -> "done" (open note / teaching note / Zotero).
If Claude is logged out or out of quota it waits 30 minutes before retrying ("Check now" retries at once).

Imports use Zotero's own connector endpoint (saveStandaloneAttachment), so Zotero recognises the metadata
itself. Local only (127.0.0.1), no API key. Drag and drop needs tkinterdnd2 (MIT): pip install "paperflow[inbox]".
"""
from __future__ import annotations

import json
import os
import pathlib
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
import uuid
from tkinter import filedialog, ttk

from . import notes as N
from . import zotero
from .config import Config
from .translate import DUAL_PREFIX

MODES = {"Read now": "read-now", "Just save": "just-save"}
CHECK_MS = 10_000
PAUSE_AFTER_ERROR = 1800
NO_COLLECTION = "(My Library)"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def open_path(target: str) -> None:
    """Open a file, folder or URL (zotero://, obsidian://) with the system handler."""
    if sys.platform == "win32":
        os.startfile(target)  # noqa: S606
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target])


class Connector:
    def __init__(self, cfg: Config):
        self.base = cfg.zotero_api.split("/api/")[0] + "/connector"

    def post(self, path, data, headers=None, timeout=30):
        req = urllib.request.Request(self.base + path, data=data, method="POST", headers=headers or {})
        with OPENER.open(req, timeout=timeout) as r:
            body = r.read().decode("utf-8")
            return r.status, (json.loads(body) if body.strip() else None)

    def collections(self):
        """[(display name, treeViewID)]; first entry is the whole library."""
        try:
            _, info = self.post("/getSelectedCollection", b"{}", {"Content-Type": "application/json"})
            lib = next(t for t in info["targets"] if t["level"] == 0)
            return [(NO_COLLECTION, lib["id"])] + [("  " * (t["level"] - 1) + t["name"], t["id"])
                                                   for t in info["targets"] if t["level"] > 0]
        except (OSError, KeyError, StopIteration, TypeError):
            return [(NO_COLLECTION, "L1")]

    def import_pdf(self, pdf: pathlib.Path, target: str, tags: list[str]) -> str | None:
        """PDF -> Zotero (metadata recognised by Zotero) -> tags + collection. Returns the recognised title."""
        sid = "paperflow-" + uuid.uuid4().hex
        meta = json.dumps({"sessionID": sid, "url": pdf.resolve().as_uri(), "title": pdf.stem})
        self.post("/saveStandaloneAttachment?sessionID=" + sid, pdf.read_bytes(),
                  {"Content-Type": "application/pdf", "X-Metadata": meta}, timeout=120)
        title = None
        try:
            code, info = self.post("/getRecognizedItem", json.dumps({"sessionID": sid}).encode(),
                                   {"Content-Type": "application/json"}, timeout=180)
            if code == 200 and info:
                title = info.get("title")
        except OSError:
            pass
        # tags/collection go on the recognised parent item, so set them after recognition
        self.post("/updateSession", json.dumps({"sessionID": sid, "target": target, "tags": tags}).encode(),
                  {"Content-Type": "application/json"})
        return title


class App:
    def __init__(self, root, cfg: Config):
        self.root, self.cfg = root, cfg
        self.zc = Connector(cfg)
        self.q, self.busy = queue.Queue(), threading.Lock()
        self.sync_proc, self.sync_started = None, "9999"
        self.teach_procs: dict[str, subprocess.Popen] = {}
        self.opened, self.full_opened, self.auto_key = set(), set(), None
        self.pause_until = 0.0
        self.log_file = cfg.logs_dir / "inbox.log"
        self.inbox = cfg.inbox_folder or (pathlib.Path.home() / "Desktop" / "paperflow-inbox")
        self.done_dir = self.inbox / "_imported"

        root.title("paperflow inbox")
        root.geometry("480x540")
        root.minsize(420, 470)
        frm = ttk.Frame(root, padding=12)
        frm.pack(fill="both", expand=True)
        ttk.Label(frm, text="What to do").grid(row=0, column=0, sticky="w")
        self.mode = tk.StringVar(value="Read now")
        box = ttk.Frame(frm)
        box.grid(row=0, column=1, sticky="w")
        for m in MODES:
            ttk.Radiobutton(box, text=m, value=m, variable=self.mode).pack(side="left", padx=4)
        ttk.Label(frm, text=f"Read now = notes + translation now;  Just save = into Zotero, tagged '{cfg.tag_to_read}'",
                  foreground="#888").grid(row=1, column=1, sticky="w")
        ttk.Label(frm, text="Collection (Just save)").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.cols = self.zc.collections()
        self.col = ttk.Combobox(frm, state="readonly", values=[c[0] for c in self.cols])
        self.col.current(0)
        self.col.grid(row=2, column=1, sticky="we", pady=(8, 0))
        self.drop = tk.Label(frm, text="Drop PDFs here\n(many at once is fine)", relief="groove", bd=2,
                             bg="#f4f6fb", fg="#445", font=("Segoe UI", 13), height=6)
        self.drop.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=12)
        btns = ttk.Frame(frm)
        btns.grid(row=4, column=0, columnspan=2, sticky="we")
        ttk.Button(btns, text="Choose files...", command=self.pick).pack(side="left")
        ttk.Button(btns, text="Open inbox folder", command=lambda: open_path(str(self.inbox))).pack(side="left", padx=6)
        ttk.Button(btns, text="Check now", command=self.check_now).pack(side="left")
        if cfg.source:
            ttk.Button(btns, text="Settings", command=lambda: open_path(str(cfg.source))).pack(side="right")
        self.logbox = tk.Listbox(frm, height=9, activestyle="none")
        self.logbox.grid(row=5, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        self.state_line = ttk.Label(frm, text="", foreground="#666")
        self.state_line.grid(row=6, column=0, columnspan=2, sticky="w", pady=(6, 0))
        frm.columnconfigure(1, weight=1)
        frm.rowconfigure(3, weight=1)
        frm.rowconfigure(5, weight=1)
        try:
            from tkinterdnd2 import DND_FILES
            self.drop.drop_target_register(DND_FILES)
            self.drop.dnd_bind("<<Drop>>", lambda e: self.add_files(root.tk.splitlist(e.data)))
        except Exception:  # noqa: BLE001 - the buttons still work
            self.drop.config(text="Drag and drop needs tkinterdnd2\n(pip install \"paperflow[inbox]\")\nUse 'Choose files...'")
        for sub in MODES.values():
            (self.inbox / sub).mkdir(parents=True, exist_ok=True)
        self.done_dir.mkdir(parents=True, exist_ok=True)
        self.log(f"Inbox folder: {self.inbox}")
        root.after(200, self.pump)
        root.after(5000, self.scan_folder)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.start_sync(["run"])
        root.after(CHECK_MS, self.check_zotero)

    # ---------- helpers ----------
    def log(self, msg):
        self.q.put(time.strftime("%H:%M ") + msg)

    def pump(self):
        try:
            while True:
                self.logbox.insert("end", self.q.get_nowait())
                self.logbox.see("end")
        except queue.Empty:
            pass
        running = self.sync_proc and self.sync_proc.poll() is None
        self.state_line.config(text=("● running (log: " + str(self.log_file) + ")" if running else
                                     f"○ watching the inbox folder and Zotero '{self.cfg.read_collection}'")
                               + "   close = stop")
        self.root.after(500, self.pump)

    def paperflow(self, args: list[str]) -> subprocess.Popen:
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        exe = pathlib.Path(sys.executable)
        if exe.name.lower() == "pythonw.exe":  # child output goes to the log; use the console interpreter
            exe = exe.with_name("python.exe")
        cmd = [str(exe), "-m", "paperflow"] + (["--config", str(self.cfg.source)] if self.cfg.source else []) + args
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} paperflow {' '.join(args)} =====\n")
        return subprocess.Popen(cmd, stdout=open(self.log_file, "a", encoding="utf-8"), stderr=subprocess.STDOUT,
                                creationflags=0x08000000 if sys.platform == "win32" else 0,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def synced(self) -> dict:
        p = self.cfg.state_dir / "synced.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    # ---------- import ----------
    def pick(self):
        files = filedialog.askopenfilenames(title="Choose PDFs", filetypes=[("PDF", "*.pdf")])
        if files:
            self.add_files(files)

    def add_files(self, files, mode=None, move_after=False):
        pdfs = [pathlib.Path(f) for f in files if str(f).lower().endswith(".pdf")]
        if len(pdfs) < len(files):
            self.log(f"skipped {len(files) - len(pdfs)} non-PDF file(s)")
        if pdfs:
            target = self.cols[self.col.current()][1]
            threading.Thread(target=self._import_many, daemon=True,
                             args=(pdfs, mode or self.mode.get(), target, move_after)).start()

    def _target(self, mode, target):
        if mode == "Read now":
            read = next((cid for name, cid in self.cols if name.strip() == self.cfg.read_collection), None)
            if not read:
                self.cols = self.zc.collections()
                read = next((cid for name, cid in self.cols if name.strip() == self.cfg.read_collection), None)
            if not read:
                self.log(f"⚠ create a Zotero collection named '{self.cfg.read_collection}' (Read now goes there); "
                         f"tagging '{self.cfg.tag_read}' instead")
                return target, [self.cfg.tag_read]
            return read, []
        return target, [self.cfg.tag_to_read]

    def _import_many(self, pdfs, mode, target, move_after):
        with self.busy:  # one at a time so Zotero's recognition does not mix them up
            col, tags = self._target(mode, target)
            for pdf in pdfs:
                self.log(f"importing {pdf.name} ({mode})")
                try:
                    title = self.zc.import_pdf(pdf, col, tags)
                    self.log(f"✔ {title or pdf.name}" + ("" if title else " (Zotero could not recognise it; file name used)"))
                    if move_after:
                        dest = self.done_dir / pdf.name
                        if dest.exists():
                            dest = self.done_dir / f"{pdf.stem}_{int(time.time())}{pdf.suffix}"
                        shutil.move(str(pdf), dest)
                except Exception as e:  # noqa: BLE001
                    self.log(f"✘ {pdf.name}: {e}")
        if pdfs and mode == "Read now":
            self.root.after(3000, lambda: self.check_zotero(force=True))

    def scan_folder(self):
        if not self.busy.locked():
            for mode, sub in MODES.items():
                found = [p for p in (self.inbox / sub).glob("*.pdf") if time.time() - p.stat().st_mtime > 3]
                if found:
                    self.add_files([str(p) for p in found], mode=mode, move_after=True)
                    break
        self.root.after(5000, self.scan_folder)

    # ---------- watch Zotero ----------
    def check_zotero(self, force=False):
        try:
            if not (self.sync_proc and self.sync_proc.poll() is None):
                todo = {i["key"] for i in zotero.trigger_items(self.cfg)} - set(self.synced())
                if todo and not force and time.time() < self.pause_until:
                    pass  # stopped last time (logged out / quota): wait before retrying
                elif todo:
                    self.log(f"{len(todo)} paper(s) to read: first pages translated in ~3 min, deep note ~10 min")
                    self.start_sync(["sync"])
                elif force:
                    self.log("nothing to read right now")
        except Exception as e:  # noqa: BLE001
            self.log(f"Zotero check failed: {e}")
        if not force:
            self.root.after(CHECK_MS, self.check_zotero)

    def check_now(self):
        self.pause_until = 0
        if self.sync_proc and self.sync_proc.poll() is None:
            self.log("still running")
            return
        self.check_zotero(force=True)

    def start_sync(self, args):
        self.sync_started = time.strftime("%Y-%m-%dT%H:%M:%S")
        self.opened, self.full_opened, self.auto_key = set(), set(), None
        self.pause_until = 0
        self.sync_proc = self.paperflow(args)
        self.root.after(1000, self.watch_sync)

    def check_ready(self):
        """Translation progress: open the first-pages preview, then the bilingual PDF in Zotero."""
        try:
            r = json.loads((self.cfg.state_dir / "ready.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        tag = (r.get("key"), "full" if r.get("full") else "preview")
        if r.get("at", "") < self.sync_started or tag in self.opened:
            return
        self.opened.add(tag)
        key = r.get("key")
        self.auto_key = self.auto_key or key  # several papers: auto-open only the first
        if r.get("preview") and pathlib.Path(r["preview"]).exists():
            self.log(f"first pages translated, start reading: {r.get('title', '')[:40]}")
            if key == self.auto_key:
                open_path(r["preview"])
            self.popup({"title": r.get("title", ""), "preview": r["preview"], "key": key})
        elif r.get("full"):
            dk = zotero.dual_attachment_key(self.cfg, key, DUAL_PREFIX)
            if dk:
                self.log(f"bilingual PDF attached in Zotero: {r.get('title', '')[:40]}")
                self.full_opened.add(key)
                if key == self.auto_key:
                    open_path(f"zotero://open-pdf/library/items/{dk}")

    def watch_sync(self):
        rc = self.sync_proc.poll()
        self.check_ready()
        if rc is None:
            self.root.after(5000, self.watch_sync)
            return
        self.log("finished" + ("" if rc == 0 else f" with errors (code {rc}); see {self.log_file}"))
        try:
            rep = json.loads((self.cfg.state_dir / "last_sync.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rep = None
        if rep and rep.get("at", "") >= self.sync_started:
            for n, d in enumerate(rep.get("done", [])):
                d["dual_key"] = zotero.dual_attachment_key(self.cfg, d.get("key", ""), DUAL_PREFIX) if d.get("key") else None
                self.popup(d)
                if d["dual_key"] and n == 0 and d.get("key") not in self.full_opened:
                    open_path(f"zotero://open-pdf/library/items/{d['dual_key']}")
            if rep.get("error"):
                self.pause_until = time.time() + PAUSE_AFTER_ERROR
                self.log(f"stopped; retrying automatically in {PAUSE_AFTER_ERROR // 60} min ('Check now' retries now)")
                self.popup({"title": "Stopped", "error": rep["error"]})
        elif rc not in (0, None):
            self.pause_until = time.time() + PAUSE_AFTER_ERROR
            self.popup({"title": "Error", "error": f"exit code {rc}; see {self.log_file}"})
        self.leftover_teach()

    # ---------- teaching note on request ----------
    def leftover_teach(self):
        """Asked during the last seconds of a run, after the run stopped looking: write it now."""
        req_dir = self.cfg.state_dir / "teach_request"
        done = self.synced()
        for f in req_dir.glob("*") if req_dir.exists() else []:
            if f.name in done and not done[f.name].get("teach"):
                self.run_teach(f.name)

    def request_teach(self, key, btn=None):
        req = N.request_file(self.cfg, key)
        req.parent.mkdir(parents=True, exist_ok=True)
        req.touch()
        if btn:
            btn.config(state="disabled", text="Writing teaching note...")
        if self.sync_proc and self.sync_proc.poll() is None and key not in self.synced():
            self.log("teaching note: written alongside the deep note")
        else:
            self.run_teach(key)

    def run_teach(self, key):
        if key in self.teach_procs and self.teach_procs[key].poll() is None:
            return
        self.teach_procs[key] = self.paperflow(["teach", key])
        self.log("writing the teaching note (~10 min)")
        self.root.after(5000, self.watch_teach)

    def watch_teach(self):
        for key, proc in list(self.teach_procs.items()):
            if proc.poll() is None:
                continue
            del self.teach_procs[key]
            try:
                r = json.loads((self.cfg.state_dir / "last_teach.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                r = {}
            if r.get("key") == key and r.get("teach_path"):
                self.popup({"title": r.get("title", key), "teach_path": r["teach_path"], "teach": True,
                            "teach_only": True, "key": key})
            else:
                self.popup({"title": "Teaching note failed",
                            "error": (r.get("error") if r.get("key") == key else None) or f"see {self.log_file}"})
        if self.teach_procs:
            self.root.after(5000, self.watch_teach)

    # ---------- popups ----------
    def popup(self, d):
        w = tk.Toplevel(self.root)
        w.title("paperflow")
        w.attributes("-topmost", True)
        w.resizable(False, False)
        f = ttk.Frame(w, padding=12)
        f.pack(fill="both")
        head = ("⚠ " + d["title"]) if d.get("error") else ("📖 Start reading" if d.get("preview") else "✅ Done")
        ttk.Label(f, text=head, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        if d.get("error"):
            ttk.Label(f, text=d["error"], wraplength=380, foreground="#a00").pack(anchor="w", pady=(4, 8))
        else:
            ttk.Label(f, text=d.get("title", ""), wraplength=380).pack(anchor="w", pady=(4, 2))
            if d.get("preview"):
                info = ("First pages translated. The full bilingual PDF opens in Zotero when ready; "
                        "the deep note follows. Want a teaching note too? Press it now and it is written alongside.")
            elif d.get("teach_only"):
                info = "Teaching note written" + (" (PDF sent to Telegram)" if self.cfg.telegram_enabled else "")
            else:
                info = ", ".join(["note"] + (["translated PDF"] if d.get("translated_pdf") else [])
                                 + (["teaching note"] if d.get("teach") else []))
            ttk.Label(f, text=info, wraplength=380, foreground="#666").pack(anchor="w", pady=(0, 8))
        row = ttk.Frame(f)
        row.pack(fill="x")

        def obsidian(p):
            open_path("obsidian://open?path=" + urllib.request.quote(p))
        if d.get("preview"):
            ttk.Button(row, text="Open first pages", command=lambda: open_path(d["preview"])).pack(side="left")
        if d.get("note"):
            ttk.Button(row, text="Open note", command=lambda: obsidian(d["note"])).pack(side="left")
        if d.get("teach_path"):
            ttk.Button(row, text="Open teaching note", command=lambda: obsidian(d["teach_path"])).pack(side="left", padx=4)
        if d.get("key") and not d.get("error") and not d.get("teach") and self.cfg.teaching != "off":
            tb = ttk.Button(row, text="Also write a teaching note" if d.get("preview") else "Write teaching note")
            tb.config(command=lambda: self.request_teach(d["key"], tb))
            tb.pack(side="left", padx=4)
        if d.get("dual_key"):
            ttk.Button(row, text="Open bilingual",
                       command=lambda: open_path(f"zotero://open-pdf/library/items/{d['dual_key']}")).pack(side="left", padx=4)
        if d.get("key"):
            ttk.Button(row, text="Zotero", command=lambda: open_path(f"zotero://select/library/items/{d['key']}")).pack(side="left")
        ttk.Button(row, text="Close", command=w.destroy).pack(side="right")
        w.update_idletasks()
        n = len([c for c in self.root.winfo_children() if isinstance(c, tk.Toplevel)])
        x = w.winfo_screenwidth() - w.winfo_width() - 20
        y = w.winfo_screenheight() - (w.winfo_height() + 20) * n - 50
        w.geometry(f"+{x}+{max(y, 0)}")
        self.root.bell()

    def close(self):
        if self.sync_proc and self.sync_proc.poll() is None:
            self.log("a run is still going; it finishes in the background")
        self.root.destroy()


def main(cfg: Config) -> int:
    zotero.ensure_running(cfg)
    try:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
    except Exception:  # noqa: BLE001
        root = tk.Tk()
    App(root, cfg)
    root.mainloop()
    return 0

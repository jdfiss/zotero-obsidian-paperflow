"""Interface text for the inbox window, popups and Telegram. `ui.language` (default: notes.language).

Add a language by copying the "en" block. Missing keys fall back to English.
"""
from __future__ import annotations

from .config import Config

STR = {
    "en": {
        "window": "paperflow inbox",
        "what": "What to do", "read": "Read now", "save": "Just save",
        "mode_hint": "Read now = notes + translation now;  Just save = into Zotero, tagged '{tag}'",
        "col_label": "Collection (Just save)", "library": "(My Library)",
        "drop": "Drop PDFs here\n(many at once is fine)",
        "no_dnd": "Drag and drop needs tkinterdnd2\n(pip install \"paperflow[inbox]\")\nUse 'Choose files...'",
        "choose": "Choose files...", "open_folder": "Open inbox folder", "check": "Check now", "settings": "Settings",
        "choose_title": "Choose PDFs",
        "folder_read": "read-now", "folder_save": "just-save", "folder_done": "_imported",
        "inbox_folder": "Inbox folder: {path}",
        "running": "● running (log: {log})", "watching": "○ watching the inbox folder and Zotero '{col}'",
        "close_stop": "   close = stop",
        "skipped": "skipped {n} non-PDF file(s)",
        "no_read_col": "⚠ create a Zotero collection named '{col}' (Read now goes there); tagging '{tag}' instead",
        "importing": "importing {name} ({mode})", "imported": "✔ {title}",
        "unrecognised": " (Zotero could not recognise it; file name used)",
        "to_read": "{n} paper(s) to read: first pages translated in ~3 min, deep note ~10 min",
        "nothing": "nothing to read right now", "zotero_failed": "Zotero check failed: {e}",
        "still_running": "still running",
        "first_pages": "first pages translated, start reading: {title}",
        "dual_attached": "bilingual PDF attached in Zotero: {title}",
        "finished": "finished", "finished_err": "finished with errors (code {rc}); see {log}",
        "stopped_retry": "stopped; retrying automatically in {min} min ('Check now' retries now)",
        "stopped": "Stopped", "error": "Error", "exit_code": "exit code {rc}; see {log}",
        "teach_writing_btn": "Writing teaching note...", "teach_alongside": "teaching note: written alongside the deep note",
        "teach_writing": "writing the teaching note (~10 min)", "teach_failed": "Teaching note failed",
        "see_log": "see {log}",
        "start_reading": "📖 Start reading", "done": "✅ Done",
        "preview_info": "First pages translated. The full bilingual PDF opens in Zotero when ready; the deep note "
                        "follows. Want a teaching note too? Press it now and it is written alongside.",
        "teach_done": "Teaching note written", "teach_sent": " (PDF sent to Telegram)",
        "sep": ", ", "note": "note", "translated_pdf": "translated PDF", "teaching_note": "teaching note",
        "open_first": "Open first pages", "open_note": "Open note", "open_teach": "Open teaching note",
        "also_teach": "Also write a teaching note", "write_teach": "Write teaching note",
        "open_dual": "Open bilingual", "zotero": "Zotero", "close": "Close",
        "still_bg": "a run is still going; it finishes in the background",
        "dual_prefix": "Bilingual - ",
        # Telegram
        "tg_none": "No new papers today", "tg_new": "<b>{n} new paper(s)</b> added to Zotero",
        "tg_note": "Note written ({how}){extra}: {title}", "tg_plus_pdf": " + translated PDF",
        "tg_plus_teach": " + teaching note", "tg_stopped": "Stopped: {e}",
    },
    "zh-TW": {
        "window": "論文投遞",
        "what": "要做什麼", "read": "要讀", "save": "只存",
        "mode_hint": "要讀＝馬上寫筆記＋翻譯；只存＝放進 Zotero、標「{tag}」",
        "col_label": "資料夾（只存用）", "library": "（我的文獻庫）",
        "drop": "把 PDF 拖到這裡\n（一次很多篇也可以）",
        "no_dnd": "拖放需要 tkinterdnd2\n（pip install \"paperflow[inbox]\"）\n請用「選檔案」",
        "choose": "選檔案…", "open_folder": "開投遞資料夾", "check": "現在檢查", "settings": "設定",
        "choose_title": "選 PDF",
        "folder_read": "要讀", "folder_save": "只存", "folder_done": "_已匯入",
        "inbox_folder": "投遞資料夾：{path}",
        "running": "● 執行中（紀錄：{log}）", "watching": "○ 看著投遞資料夾和 Zotero「{col}」",
        "close_stop": "　關掉＝停止",
        "skipped": "略過 {n} 個不是 PDF 的檔案",
        "no_read_col": "⚠ 請在 Zotero 建一個叫「{col}」的資料夾（要讀會放那裡）；這次先改標「{tag}」",
        "importing": "匯入 {name}（{mode}）", "imported": "✔ {title}",
        "unrecognised": "（Zotero 認不出書目，先用檔名）",
        "to_read": "{n} 篇要讀：約 3 分鐘先出前幾頁中英對照，深度筆記約 10 分鐘",
        "nothing": "目前沒有要讀的", "zotero_failed": "檢查 Zotero 失敗：{e}",
        "still_running": "還在跑",
        "first_pages": "前幾頁翻好了，可以開始讀：{title}",
        "dual_attached": "完整中英對照已掛進 Zotero：{title}",
        "finished": "完成", "finished_err": "結束但有錯誤（代碼 {rc}），看 {log}",
        "stopped_retry": "停下來了；{min} 分鐘後自動再試（按「現在檢查」馬上試）",
        "stopped": "停下來了", "error": "錯誤", "exit_code": "結束代碼 {rc}，看 {log}",
        "teach_writing_btn": "教學筆記撰寫中…", "teach_alongside": "教學筆記：跟深度筆記一起寫",
        "teach_writing": "開始寫教學筆記（約 10 分鐘）", "teach_failed": "教學筆記失敗",
        "see_log": "看 {log}",
        "start_reading": "📖 開始讀", "done": "✅ 完成",
        "preview_info": "前幾頁翻好了。完整中英對照好了會在 Zotero 打開，深度筆記接著來。"
                        "也想要教學筆記？現在按，會跟深度筆記一起寫。",
        "teach_done": "教學筆記寫好了", "teach_sent": "（PDF 已傳到 Telegram）",
        "sep": "、", "note": "筆記", "translated_pdf": "中文 PDF", "teaching_note": "教學筆記",
        "open_first": "打開前幾頁", "open_note": "打開筆記", "open_teach": "打開教學筆記",
        "also_teach": "也要教學筆記", "write_teach": "寫教學筆記",
        "open_dual": "打開中英對照", "zotero": "Zotero", "close": "關閉",
        "still_bg": "還有工作在跑，會在背景跑完",
        "dual_prefix": "中英對照 - ",
        "tg_none": "今天沒有新論文", "tg_new": "<b>{n} 篇新論文</b>已加進 Zotero",
        "tg_note": "筆記寫好了（{how}）{extra}：{title}", "tg_plus_pdf": "＋中文 PDF",
        "tg_plus_teach": "＋教學筆記", "tg_stopped": "停下來了：{e}",
    },
}


def lang(cfg: Config | None) -> str:
    want = (getattr(cfg, "ui_language", "") or getattr(cfg, "note_language", "") or "en") if cfg else "en"
    return want if want in STR else "en"


def t(cfg: Config | None, key: str, **kw) -> str:
    s = STR[lang(cfg)].get(key, STR["en"][key])
    return s.format(**kw) if kw else s


def dual_prefixes() -> tuple[str, ...]:
    """Every language's prefix, so attachments made under another UI language are still found."""
    return tuple(dict.fromkeys(v["dual_prefix"] for v in STR.values()))

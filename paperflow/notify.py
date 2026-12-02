"""Optional Telegram summary. The bot token and chat id come from environment variables named in
paperflow.toml ([telegram] token_env / chat_id_env); they are never written to disk or printed."""
from __future__ import annotations

import datetime
import html
import json
import os
import urllib.parse
import urllib.request

from .config import Config


def message(disc: dict | None, sync: dict | None) -> str:
    e = html.escape
    lines = ["<b>paperflow</b> " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M")]
    if disc is not None:
        ok = [p for p in disc.get("papers", []) if "error" not in p]
        if not ok:
            lines.append("\nNo new papers today")
        else:
            lines.append(f"\n<b>{len(ok)} new paper(s)</b> added to Zotero")
            for p in ok:
                lines.append(f"• [{e(p['collection'])}] <a href=\"https://arxiv.org/abs/{e(p['id'])}\">"
                             f"{e(p['title'][:100])}</a>")
    if sync:
        for d in sync.get("done", []):
            extra = " + translated PDF" if d.get("translated_pdf") else ""
            lines.append(f"\nNote written ({e(d['how'])}){extra}: {e(d['title'][:100])}")
        if sync.get("error"):
            lines.append(f"\nStopped: {e(sync['error'])}")
    return "\n".join(lines)


def send(cfg: Config, text: str) -> bool:
    if not cfg.telegram_enabled:
        return False
    token, chat = os.environ.get(cfg.telegram_token_env), os.environ.get(cfg.telegram_chat_env)
    if not token or not chat:
        print(f"[telegram] set {cfg.telegram_token_env} and {cfg.telegram_chat_env} to enable")
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000], "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=20) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception as ex:  # noqa: BLE001
        print(f"[telegram] send failed: {type(ex).__name__}")  # not the exception text: it can contain the token
        return False

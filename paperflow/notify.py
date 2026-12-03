"""Optional Telegram summary. The bot token and chat id come from environment variables named in
paperflow.toml ([telegram] token_env / chat_id_env); they are never written to disk or printed."""
from __future__ import annotations

import datetime
import html
import json
import os
import pathlib
import urllib.parse
import urllib.request
import uuid

from .config import Config


def message(disc: dict | None, sync: dict | None, cfg: Config | None = None) -> str:
    from .i18n import t
    e = html.escape
    lines = ["<b>paperflow</b> " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M")]
    if disc is not None:
        ok = [p for p in disc.get("papers", []) if "error" not in p]
        if not ok:
            lines.append("\n" + t(cfg, "tg_none"))
        else:
            lines.append("\n" + t(cfg, "tg_new", n=len(ok)))
            for p in ok:
                lines.append(f"• [{e(p['collection'])}] <a href=\"https://arxiv.org/abs/{e(p['id'])}\">"
                             f"{e(p['title'][:100])}</a>")
                if p.get("one_liner"):
                    lines.append(f"   ↳ {e(p['one_liner'])}")
    if sync:
        for d in sync.get("done", []):
            extra = (t(cfg, "tg_plus_pdf") if d.get("translated_pdf") else "") + \
                (t(cfg, "tg_plus_teach") if d.get("teach") else "")
            lines.append("\n" + t(cfg, "tg_note", how=e(d["how"]), extra=extra, title=e(d["title"][:100])))
        if sync.get("error"):
            lines.append("\n" + t(cfg, "tg_stopped", e=e(sync["error"])))
    return "\n".join(lines)


def _creds(cfg: Config):
    if not cfg.telegram_enabled:
        return None, None
    token, chat = os.environ.get(cfg.telegram_token_env), os.environ.get(cfg.telegram_chat_env)
    if (not token or not chat) and cfg.telegram_credentials_file and cfg.telegram_credentials_file.exists():
        try:  # a JSON file kept outside the repo: {"telegram_bot_token": ..., "telegram_chat_id": ...}
            j = json.loads(cfg.telegram_credentials_file.read_text(encoding="utf-8"))
            token = j.get("telegram_bot_token") or j.get("token")
            chat = str(j.get("telegram_chat_id") or j.get("chat_id") or "")
        except (OSError, ValueError):
            pass
    if not token or not chat:
        print(f"[telegram] set {cfg.telegram_token_env} and {cfg.telegram_chat_env} to enable")
        return None, None
    return token, chat


def send_document(cfg: Config, path, caption: str = "") -> bool:
    """Send a file (Telegram bots: up to 50 MB)."""
    token, chat = _creds(cfg)
    path = pathlib.Path(path)
    if not token or not path.exists() or path.stat().st_size > 49_000_000:
        return False
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
             for k, v in (("chat_id", str(chat)), ("caption", caption[:1000]))]
    fname = path.name.replace('"', "'")
    parts.append((f'--{b}\r\nContent-Disposition: form-data; name="document"; filename="{fname}"\r\n'
                  "Content-Type: application/pdf\r\n\r\n").encode("utf-8") + path.read_bytes() + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendDocument", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception as ex:  # noqa: BLE001
        print(f"[telegram] file send failed: {type(ex).__name__}")  # not the text: it can contain the token
        return False


def repeated_error(cfg: Config, err: str, hours: int = 6) -> bool:
    """True if the same error was already sent within `hours` (a retry loop must not spam the chat)."""
    p = cfg.state_dir / "last_error.json"
    now = datetime.datetime.now()
    try:
        last = json.loads(p.read_text(encoding="utf-8"))
        if last["error"] == err and now - datetime.datetime.fromisoformat(last["at"]) < datetime.timedelta(hours=hours):
            return True
    except (OSError, ValueError, KeyError):
        pass
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"error": err, "at": now.isoformat(timespec="seconds")}), encoding="utf-8")
    return False


def send(cfg: Config, text: str) -> bool:
    token, chat = _creds(cfg)
    if not token:
        return False
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000], "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=20) as r:
            return bool(json.loads(r.read()).get("ok"))
    except Exception as ex:  # noqa: BLE001
        print(f"[telegram] send failed: {type(ex).__name__}")  # not the exception text: it can contain the token
        return False

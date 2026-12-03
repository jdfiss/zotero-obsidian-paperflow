"""Load paperflow.toml (see config.example.toml). Every path may use ~ and environment variables."""
from __future__ import annotations

import os
import pathlib
import tomllib
from dataclasses import dataclass, field

DEFAULT_LOCATIONS = [
    pathlib.Path.cwd() / "paperflow.toml",
    pathlib.Path.home() / ".paperflow" / "paperflow.toml",
]


def _path(s: str | None) -> pathlib.Path | None:
    if not s:
        return None
    return pathlib.Path(os.path.expandvars(os.path.expanduser(s)))


@dataclass
class Topic:
    collection: str
    keywords: list[str] = field(default_factory=list)
    use_hf: bool = True
    arxiv_query: str = ""
    enabled: bool = True
    path: str = ""  # optional nested collection path, e.g. "Research/Agents" (created if missing)

    @property
    def target(self) -> str:
        return self.path or self.collection


@dataclass
class Config:
    notes_dir: pathlib.Path
    state_dir: pathlib.Path
    zotero_exe: pathlib.Path | None
    zotero_api: str
    tag_read: str
    tag_to_read: str
    tag_auto: str
    keep_tags: list[str]
    note_engine: str
    note_language: str
    reader_profile: str
    research_interests: str
    convert_zh_cn_to_zh_tw: bool
    translate_enabled: bool
    translate_engine: str
    translate_lang_in: str
    translate_lang_out: str
    pdf2zh: str
    days: int
    max_per_topic: int
    hf_min_upvotes: int
    similarity_min_corpus: int
    embed_model: str
    topics: list[Topic]
    telegram_enabled: bool
    telegram_token_env: str
    telegram_chat_env: str
    # v0.2
    read_collection: str = "To read"
    move_out_after_notes: bool = True
    teaching: str = "ask"
    teaching_example: pathlib.Path | None = None
    related_topics: bool = True
    preview_pages: int = 3
    dual: bool = True
    attach_dual: bool = True
    patch_bing: bool = True
    send_note_pdfs: bool = True
    chrome: str = ""
    katex_dir: str = ""
    inbox_folder: pathlib.Path | None = None
    one_liners: bool = True
    telegram_credentials_file: pathlib.Path | None = None
    progress_module_dir: pathlib.Path | None = None
    daily_digest: bool = True
    ui_language: str = ""
    fallback_collection: str = ""
    remove_tags_after_notes: list[str] = field(default_factory=list)
    source: pathlib.Path | None = None

    @property
    def downloads_dir(self) -> pathlib.Path:
        return self.state_dir / "downloads"

    @property
    def logs_dir(self) -> pathlib.Path:
        return self.state_dir / "logs"


def find_config(explicit: str | None = None) -> pathlib.Path | None:
    if explicit:
        return _path(explicit)
    env = os.environ.get("PAPERFLOW_CONFIG")
    if env:
        return _path(env)
    for p in DEFAULT_LOCATIONS:
        if p.exists():
            return p
    return None


def load(explicit: str | None = None) -> Config:
    src = find_config(explicit)
    if not src or not src.exists():
        raise SystemExit("No paperflow.toml found. Run `paperflow setup` (asks a few questions and writes it).")
    raw = tomllib.loads(src.read_text(encoding="utf-8"))
    return from_dict(raw, src)


def from_dict(raw: dict, src: pathlib.Path | None = None) -> Config:
    paths, z, notes = raw.get("paths", {}), raw.get("zotero", {}), raw.get("notes", {})
    tr, disc, tg = raw.get("translate", {}), raw.get("discover", {}), raw.get("telegram", {})
    inbox = raw.get("inbox", {})
    if not paths.get("notes_dir"):
        raise SystemExit("paths.notes_dir is required in paperflow.toml")
    return Config(
        notes_dir=_path(paths["notes_dir"]),
        state_dir=_path(paths.get("state_dir", "~/.paperflow")),
        zotero_exe=_path(paths.get("zotero_exe")),
        zotero_api=z.get("api", "http://127.0.0.1:23119/api/users/0"),
        tag_read=z.get("tag_read", "read"),
        tag_to_read=z.get("tag_to_read", "to-read"),
        tag_auto=z.get("tag_auto", "auto"),
        keep_tags=list(z.get("keep_tags", ["reading", "read", "important"])),
        note_engine=notes.get("engine", "auto"),
        note_language=notes.get("language", "en"),
        reader_profile=notes.get("reader_profile", "a graduate student"),
        research_interests=notes.get("research_interests", ""),
        convert_zh_cn_to_zh_tw=bool(notes.get("convert_zh_cn_to_zh_tw", False)),
        translate_enabled=bool(tr.get("enabled", False)),
        translate_engine=tr.get("engine", "bing"),
        translate_lang_in=tr.get("lang_in", "en"),
        translate_lang_out=tr.get("lang_out", "zh-TW"),
        pdf2zh=tr.get("pdf2zh", ""),
        days=int(disc.get("days", 2)),
        max_per_topic=int(disc.get("max_per_topic", 2)),
        hf_min_upvotes=int(disc.get("hf_min_upvotes", 10)),
        similarity_min_corpus=int(disc.get("similarity_min_corpus", 5)),
        embed_model=disc.get("embed_model", "BAAI/bge-small-en-v1.5"),
        topics=[Topic(**{k: v for k, v in t.items() if k in Topic.__dataclass_fields__}) for t in disc.get("topics", [])],
        telegram_enabled=bool(tg.get("enabled", False)),
        telegram_token_env=tg.get("token_env", "PAPERFLOW_TG_TOKEN"),
        telegram_chat_env=tg.get("chat_id_env", "PAPERFLOW_TG_CHAT_ID"),
        read_collection=z.get("read_collection", "To read"),
        move_out_after_notes=bool(z.get("move_out_after_notes", True)),
        teaching=str(notes.get("teaching", "ask")),
        teaching_example=_path(notes.get("teaching_example")),
        related_topics=bool(notes.get("related_topics", True)),
        preview_pages=int(tr.get("preview_pages", 3)),
        dual=bool(tr.get("dual", True)),
        attach_dual=bool(tr.get("attach_dual", True)),
        patch_bing=bool(tr.get("patch_bing", True)),
        send_note_pdfs=bool(tg.get("send_note_pdfs", True)),
        chrome=notes.get("chrome", ""),
        katex_dir=notes.get("katex_dir", ""),
        inbox_folder=_path(inbox.get("folder", "~/Desktop/paperflow-inbox")),
        one_liners=bool(disc.get("one_liners", True)),
        telegram_credentials_file=_path(tg.get("credentials_file")),
        progress_module_dir=_path(raw.get("progress", {}).get("module_dir")),
        daily_digest=bool(disc.get("daily_digest", True)),
        ui_language=str(raw.get("ui", {}).get("language", "")),
        fallback_collection=str(z.get("fallback_collection", "")),
        remove_tags_after_notes=list(z.get("remove_tags_after_notes", [])),
        source=src,
    )


def dpn_configured() -> bool:
    return (pathlib.Path.home() / ".deeppapernote" / "config.json").exists()


def use_dpn(cfg: Config) -> bool:
    """engine "auto" (default): DeepPaperNote when it is set up, otherwise the quick note."""
    return cfg.note_engine == "deeppapernote" or (cfg.note_engine == "auto" and dpn_configured())


def default_config_path() -> pathlib.Path:
    return pathlib.Path.home() / ".paperflow" / "paperflow.toml"

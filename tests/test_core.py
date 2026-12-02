import pathlib
import tomllib

from paperflow import config, discover, notes, notify, zotero

EXAMPLE = pathlib.Path(__file__).parents[1] / "paperflow" / "config.example.toml"


def cfg(**over):
    raw = tomllib.loads(EXAMPLE.read_text(encoding="utf-8"))
    raw["paths"]["notes_dir"] = str(over.get("notes_dir", "/tmp/notes"))
    raw["notes"].update(over.get("notes", {}))
    return config.from_dict(raw)


def test_example_config_loads():
    c = cfg()
    assert c.tag_read == "read" and c.topics and c.topics[0].collection == "Agents"
    assert c.downloads_dir.name == "downloads"


def test_relevant_needs_title_hit_or_two_abstract_hits():
    kw = ["GRPO", "reward model"]
    assert discover.relevant({"title": "Scaling GRPO", "summary": ""}, kw)
    assert not discover.relevant({"title": "x", "summary": "uses GRPO"}, kw)
    assert discover.relevant({"title": "x", "summary": "GRPO with a reward model"}, kw)


def test_arxiv_id_and_paper_ref():
    d = {"title": "T", "url": "https://arxiv.org/abs/2611.41522v1"}
    assert zotero.arxiv_id(d) == "2611.41522"
    assert notes.paper_ref(d) == "T; arXiv 2611.41522"
    assert zotero.arxiv_id({"url": "https://example.com/1234.56789"}) is None


def test_headings_follow_language():
    assert notes.h(cfg(), "highlights") == "My highlights"
    assert notes.h(cfg(notes={"language": "zh-TW"}), "highlights") == "我畫的重點"


def test_finalize_inserts_links_without_calling_claude(tmp_path, monkeypatch):
    c = cfg(notes_dir=tmp_path)
    note = tmp_path / "Paper.md"
    note.write_text("---\ntitle: x\n---\n# Paper\n\nbody\n\n## My notes\n", encoding="utf-8")
    monkeypatch.setattr(notes, "claude", lambda *a, **k: "## My highlights\n- a\n## Relevance to my research\n- b")
    out = notes.finalize(c, note, {"key": "ABCD1234", "data": {"title": "x"}}, ["Agents"], [], None)
    text = out.read_text(encoding="utf-8")
    assert "zotero://select/library/items/ABCD1234" in text
    assert text.index("## My highlights") < text.index("## My notes")
    assert 'topics: ["Agents"]' in text


def test_message_escapes_html():
    m = notify.message({"papers": [{"id": "1", "title": "<b>", "collection": "A"}]}, None)
    assert "&lt;b&gt;" in m and "1 new paper" in m

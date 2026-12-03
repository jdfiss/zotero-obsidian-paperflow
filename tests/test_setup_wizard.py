import tomllib

from paperflow import config, setup_wizard


def test_render_is_valid_toml_and_loads(tmp_path):
    a = dict(zotero_exe="", notes_dir=str(tmp_path / 'My "Papers"'), language="zh-TW", interests="RL, agents",
             read_collection="要讀", translate=True, lang_out="zh-TW", telegram=False, topics=["Agents", "RL"])
    raw = tomllib.loads(setup_wizard.render(a))
    cfg = config.from_dict(raw)
    assert cfg.read_collection == "要讀" and cfg.convert_zh_cn_to_zh_tw and cfg.translate_enabled
    assert [t.collection for t in cfg.topics] == ["Agents", "RL"] and cfg.topics[0].keywords == ["Agents"]
    assert cfg.note_engine == "auto"


def test_minimal_config_defaults(tmp_path):
    cfg = config.from_dict({"paths": {"notes_dir": str(tmp_path)}})
    assert cfg.read_collection == "To read" and not cfg.translate_enabled and cfg.topics == []


def test_guess_topic_prefers_title_hits():
    from paperflow import zotero
    cfg = config.from_dict({"paths": {"notes_dir": "."}, "discover": {"topics": [
        {"collection": "RL", "keywords": ["GRPO", "reinforcement learning"]},
        {"collection": "RAG", "keywords": ["retrieval", "RAG"]},
        {"collection": "Off", "keywords": ["blueprint"], "enabled": False}]}})
    d = {"title": "EGBO: Blueprint Optimization via Reinforcement Learning for RAG",
         "abstractNote": "retrieval retrieval evidence"}
    assert zotero.guess_topic(cfg, d).collection == "RAG"
    assert zotero.guess_topic(cfg, {"title": "Cooking", "abstractNote": ""}) is None
    assert zotero.guess_topic(cfg, {"title": "A blueprint", "abstractNote": ""}).collection == "Off"


def test_daily_digest(tmp_path):
    from paperflow import discover
    cfg = config.from_dict({"paths": {"notes_dir": str(tmp_path)}, "notes": {"language": "zh-TW"},
                            "zotero": {"read_collection": "要讀"}})
    rep = {"papers": [{"id": "2612.01200", "title": "A | B", "collection": "RAG", "src": "HF", "score": 12,
                       "one_liner": "一句話"}, {"id": "x", "title": "bad", "collection": "RAG", "src": "HF",
                                              "score": 0, "error": "e"}]}
    f = discover.write_digest(cfg, rep)
    t = f.read_text(encoding="utf-8")
    assert f.parent.name == "每日新論文" and "「要讀」" in t and "A / B" in t and "bad" not in t
    discover.write_digest(cfg, rep)
    assert f.read_text(encoding="utf-8").count("2612.01200") == 2

"""Find new papers every day and add them to Zotero (tagged to-read + auto).

Sources, no API key needed:
  - Hugging Face Daily Papers (community-curated, has upvotes)
  - arXiv API keyword queries (for topics HF rarely covers)

Ranking: once your library has enough papers, candidates are ranked by embedding similarity to the
papers you actually keep (idea from TideDra/zotero-arxiv-daily, re-implemented here); before that,
by keyword hits and upvotes. Papers already seen (even if you deleted them) are never added again.
"""
from __future__ import annotations

import datetime
import json
import math
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import zotero
from .config import Config, Topic

UA = {"User-Agent": "paperflow/0.1 (+https://github.com/jdfiss/zotero-obsidian-paperflow)"}


def http_get(url: str, timeout: int = 30) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode("utf-8")


def match_score(text: str, keywords: list[str]) -> int:
    t = text.lower()
    return sum(1 for k in keywords if re.search(r"\b" + re.escape(k.lower()) + r"\b", t))


def relevant(p: dict, keywords: list[str]) -> bool:
    """A title hit, or two or more abstract hits."""
    return match_score(p["title"], keywords) >= 1 or match_score(p["summary"], keywords) >= 2


class LibraryRanker:
    """Similarity to your Zotero library.

    corpus = items you added yourself, plus auto-added items you promoted to one of `keep_tags`
    weight of the i-th most recently added item: 1 / (1 + log10(i + 1)), normalised
    score = sum_i w_i * cos(candidate, item_i) * 10
    """

    def __init__(self, cfg: Config):
        self.ready, self.status = False, ""
        try:
            corpus = self._load_corpus(cfg)
        except Exception as e:  # noqa: BLE001
            self.status = f"could not read Zotero library ({e}); ranking by keywords"
            return
        if len(corpus) < cfg.similarity_min_corpus:
            self.status = (f"library has {len(corpus)} usable papers (< {cfg.similarity_min_corpus}); "
                           "ranking by keywords")
            return
        try:
            import numpy as np
            from fastembed import TextEmbedding
        except ImportError:
            self.status = "fastembed not installed (pip install 'paperflow[rank]'); ranking by keywords"
            return
        self.np = np
        self.model = TextEmbedding(cfg.embed_model)
        corpus.sort(key=lambda x: x[0], reverse=True)
        w = 1 / (1 + np.log10(np.arange(len(corpus)) + 1))
        self.w = w / w.sum()
        self.lib = self._embed([t for _, t in corpus])
        self.ready = True
        self.status = f"ranking by similarity to {len(corpus)} library papers"

    @staticmethod
    def _load_corpus(cfg: Config) -> list[tuple[str, str]]:
        keep = set(cfg.keep_tags)
        out = []
        for it in zotero.get_all(cfg, "/items/top?format=json"):
            d = it["data"]
            if d.get("itemType") in ("attachment", "note", "annotation"):
                continue
            tags = {x["tag"] for x in d.get("tags", [])}
            if cfg.tag_auto in tags and not (tags & keep):
                continue
            text = (d.get("title", "") + ". " + d.get("abstractNote", "")).strip()
            if len(text) > 20:
                out.append((d.get("dateAdded", ""), text))
        return out

    def _embed(self, texts):
        v = self.np.array(list(self.model.embed(texts)))
        return v / self.np.linalg.norm(v, axis=1, keepdims=True)

    def scores(self, cands: list[dict]) -> list:
        if not self.ready or not cands:
            return [None] * len(cands)
        c = self._embed([p["title"] + ". " + p["summary"] for p in cands])
        return list(((c @ self.lib.T) * self.w).sum(axis=1) * 10)


def hf_candidates(days: int) -> list[dict]:
    out = []
    for i in range(days):
        day = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
        try:
            for p in json.loads(http_get(f"https://huggingface.co/api/daily_papers?date={day}&limit=100")):
                pp = p["paper"]
                out.append({"id": pp["id"], "title": pp["title"], "summary": pp.get("summary", ""),
                            "score": pp.get("upvotes", 0), "src": "HF"})
        except Exception as e:  # noqa: BLE001
            if i:  # today's list is often not out yet
                print(f"HF {day}: {e}")
        time.sleep(0.5)
    return out


def arxiv_candidates(query: str, days: int, max_results: int = 50) -> list[dict]:
    q = urllib.parse.urlencode({"search_query": query, "sortBy": "submittedDate",
                                "sortOrder": "descending", "max_results": max_results})
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(http_get(f"http://export.arxiv.org/api/query?{q}", timeout=60))
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    out = []
    for e in root.findall("a:entry", ns):
        pub = datetime.datetime.fromisoformat(e.find("a:published", ns).text.replace("Z", "+00:00"))
        if pub < cutoff:
            continue
        aid = re.sub(r"v\d+$", "", e.find("a:id", ns).text.rsplit("/abs/", 1)[-1])
        out.append({"id": aid, "title": " ".join(e.find("a:title", ns).text.split()),
                    "summary": e.find("a:summary", ns).text or "", "score": 0, "src": "arXiv"})
    time.sleep(3)  # arXiv asks for a 3 s gap between calls
    return out


def pick(cfg: Config, topic: Topic, hf: list[dict], seen: set, already: list, ranker: LibraryRanker) -> list[dict]:
    pool = []
    if topic.use_hf:
        pool += [p for p in hf if relevant(p, topic.keywords) and p["score"] >= cfg.hf_min_upvotes]
    if topic.arxiv_query:
        try:
            pool += [p for p in arxiv_candidates(topic.arxiv_query, cfg.days) if relevant(p, topic.keywords)]
        except Exception as e:  # noqa: BLE001
            print(f"arXiv ({topic.collection}): {e}")
    taken = {p["id"] for p, _ in already}
    uniq: dict[str, dict] = {}
    for p in pool:
        if p["id"] not in seen and p["id"] not in taken:
            uniq.setdefault(p["id"], p)
    cands = list(uniq.values())
    for p, s in zip(cands, ranker.scores(cands)):
        p["sim"] = s
    if ranker.ready:
        key = lambda p: p["sim"] + 0.3 * math.log10(1 + p["score"])  # noqa: E731
    else:
        key = lambda p: (min(match_score(p["title"], topic.keywords), 2), p["score"])  # noqa: E731
    return sorted(cands, key=key, reverse=True)[: cfg.max_per_topic]


def run(cfg: Config, dry_run: bool = False, days: int | None = None) -> dict:
    if days:
        cfg.days = days
    seen_file = cfg.state_dir / "seen.json"
    seen = set(json.loads(seen_file.read_text(encoding="utf-8"))) if seen_file.exists() else set()
    hf = hf_candidates(cfg.days)
    print(f"[discover] Hugging Face: {len(hf)} papers in the last {cfg.days} day(s)")
    ranker = LibraryRanker(cfg)
    print(f"[discover] {ranker.status}")
    picks: list[tuple[dict, str]] = []
    for i, t in enumerate(cfg.topics, 1):
        picks += [(p, t.collection) for p in pick(cfg, t, hf, seen, picks, ranker)]
        print(f"[discover] topic {i}/{len(cfg.topics)} {t.collection}")
    for p, c in picks:
        sim = f"sim {p['sim']:.2f}  " if p.get("sim") is not None else ""
        print(f"  [{c}] {p['src']} {p['score']:>3} votes  {sim}{p['id']}  {p['title'][:90]}")
    report = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "papers": []}
    if dry_run:
        return report
    for p, c in picks:
        row = {"id": p["id"], "title": p["title"], "collection": c, "src": p["src"], "score": p["score"]}
        try:
            zotero.add_arxiv(cfg, p["id"], c)
        except Exception as e:  # noqa: BLE001
            print(f"  could not add {p['id']}: {e}")
            row["error"] = str(e)[:100]
        report["papers"].append(row)
        seen.add(p["id"])
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    seen_file.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    (cfg.state_dir / "last_discover.json").write_text(json.dumps(report, ensure_ascii=False, indent=1),
                                                       encoding="utf-8")
    print(f"[discover] added {sum('error' not in r for r in report['papers'])} paper(s) to Zotero")
    return report

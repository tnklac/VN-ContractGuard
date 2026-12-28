"""Search Vietnamese statutory text and the project's curated legal keywords."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer

_DEFAULT_LAWS_DIR = Path(__file__).resolve().parents[3] / "data" / "laws"
_ARTICLE_RE = re.compile(r"\bđiều\s+(\d+[a-zđ]?)\b")
_METADATA = ("edition", "historical", "effective_from", "effective_until")


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().replace(" năm ", " ").split())


class LawStore:
    """Index each citation once. Official article text takes priority over summaries."""

    def __init__(self, laws_dir: Path | None = None) -> None:
        self.laws_dir = Path(laws_dir) if laws_dir else _DEFAULT_LAWS_DIR
        self.articles: list[dict[str, Any]] = []
        self._aliases: dict[str, set[str]] = {}
        self._load_data()
        self._build_index()

    def _load_data(self) -> None:
        docs = {}
        for name in ("blld_2019", "blds_2015_ltm_2005", "blld_2012", "legal_updates"):
            path = self.laws_dir / f"{name}.json"
            if path.exists():
                for item in json.loads(path.read_text(encoding="utf-8")):
                    docs[item["law_short"], item["article"]] = item

        for path in sorted((self.laws_dir / "texts").glob("*.json")):
            book = json.loads(path.read_text(encoding="utf-8"))
            short = book["law_short"]
            meta = {k: book[k] for k in ("law", "law_short", *_METADATA) if k in book}
            for item in book["articles"]:
                key = short, item["article"]
                keywords = docs.get(key, {}).get("keywords", [])
                url = book["sources"][item.get("source_index", 0)]["url"]
                if "page" in item:
                    url += f"#page={item['page']}"
                docs[key] = dict(meta, **item, keywords=keywords, source_url=url)

        # Retain the legacy paragraph citation used by the probation checker.
        manager = docs.get(("LDN 2020", "Điều 4 khoản 24"))
        definitions = docs.get(("LDN 2020", "Điều 4"))
        if manager and definitions:
            paragraph = next(
                line for line in definitions["content"].splitlines() if line.startswith("24. ")
            )
            manager.update(
                content=paragraph,
                source_url=definitions["source_url"],
                edition=definitions["edition"],
            )
        self.articles = list(docs.values())
        self._citations = {}
        for doc in self.articles:
            law = doc["law_short"]
            if law not in self._aliases:
                aliases = {law, doc["law"]}
                if "edition" in doc:
                    aliases.add(doc["edition"].split(" · ")[0])
                self._aliases[law] = {_normalize(s) for s in aliases}
            for alias in self._aliases[law]:
                self._citations[alias, _normalize(doc["article"])] = doc

    def _build_index(self) -> None:
        if not self.articles:
            return
        # Character n-grams on the entire corpus would dominate memory and startup.
        headings = [f"{d['title']} {' '.join(d.get('keywords', []))}" for d in self.articles]
        self._word_vec = TfidfVectorizer(sublinear_tf=True)
        self._char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
        self._word_matrix = self._word_vec.fit_transform(
            f"{title} {doc['content']}" for title, doc in zip(headings, self.articles)
        )
        self._char_matrix = self._char_vec.fit_transform(headings)

    def search(self, query: str, law_name: str = "all", top_k: int = 4) -> list[dict[str, Any]]:
        text = _normalize(query)
        if not self.articles or not text or top_k <= 0:
            return []
        law_filter = _normalize(law_name)
        explicit = law_filter not in ("", "all")
        # A missing numbered article must not silently resolve to a different one.
        reference = re.fullmatch(
            r"(?:(.+?)\s+(?:-\s+)?)?(điều\s+\d+[a-zđ]?(?: khoản \d+)?)", text
        )
        if reference:
            alias = reference[1] or law_filter
            if any(alias in names for names in self._aliases.values()):
                doc = self._citations.get((alias, reference[2]))
                if not doc:
                    return []
                if explicit and not any(
                    law_filter in name for name in self._aliases[doc["law_short"]]
                ):
                    return []
                return [self._result(doc, 1.0)]
        # A signature date alone must never activate an expired statute.
        named = {
            law
            for law, aliases in self._aliases.items()
            if any(alias == law_filter if explicit else alias in text for alias in aliases)
        }
        allowed = set()
        for law, aliases in self._aliases.items():
            if named and law not in named:
                continue
            if explicit and not any(law_filter in alias for alias in aliases):
                continue
            allowed.add(law)

        numbers = set(_ARTICLE_RE.findall(text))
        words = self._word_matrix @ self._word_vec.transform([text]).T
        chars = self._char_matrix @ self._char_vec.transform([text]).T
        scores = (words * 0.5 + chars * 0.35).toarray().ravel()
        scored = []
        for idx, doc in enumerate(self.articles):
            law = doc["law_short"]
            if law not in allowed or (doc.get("historical") and law not in named):
                continue
            score = float(scores[idx])
            kws = doc.get("keywords", [])
            if kws:
                score += min(0.25, 0.10 * sum(kw.lower() in text for kw in kws))
            if numbers and numbers.intersection(_ARTICLE_RE.findall(doc["article"].lower())):
                score += 1.0 if named else 0.35
                if doc["article"].lower() in text and "khoản" in doc["article"]:
                    score += 0.5
            scored.append((score, doc))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [self._result(doc, score) for score, doc in scored[:top_k]]

    @staticmethod
    def _result(doc: dict[str, Any], score: float) -> dict[str, Any]:
        fields = ("law", "law_short", "article", "title", "content", "source_url", *_METADATA)
        return {**{k: doc[k] for k in fields if k in doc}, "score": round(min(score, 1.0), 4)}

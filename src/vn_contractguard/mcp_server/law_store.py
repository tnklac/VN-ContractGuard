"""Vietnamese legal knowledge store with hybrid TF-IDF word + char-ngram + keyword retriever."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_DEFAULT_LAWS_DIR = Path(__file__).resolve().parents[3] / "data" / "laws"
_ARTICLE_RE = re.compile(r"(?i)điều\s+(\d+)")


class LawStore:
    """Loads statutory JSON files and provides hybrid Vietnamese legal search."""

    def __init__(self, laws_dir: Path | None = None) -> None:
        self.laws_dir = Path(laws_dir) if laws_dir else _DEFAULT_LAWS_DIR
        self.articles: list[dict[str, Any]] = []
        self.updates: list[dict[str, Any]] = []
        self._load_data()
        self._build_index()

    def _load_data(self) -> None:
        main_files = ["blld_2019.json", "blds_2015_ltm_2005.json"]
        for fname in main_files:
            fpath = self.laws_dir / fname
            if fpath.exists():
                data = json.loads(fpath.read_text(encoding="utf-8"))
                self.articles.extend(data)

        updates_path = self.laws_dir / "legal_updates.json"
        if updates_path.exists():
            self.updates = json.loads(updates_path.read_text(encoding="utf-8"))
            self.articles.extend(self.updates)

    def _build_index(self) -> None:
        corpus = [self._doc_text(doc) for doc in self.articles]
        if not corpus:
            self._word_vec = None
            self._char_vec = None
            self._word_matrix = None
            self._char_matrix = None
            return

        self._word_vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        self._char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            lowercase=True,
        )
        self._word_matrix = self._word_vec.fit_transform(corpus)
        self._char_matrix = self._char_vec.fit_transform(corpus)

    @staticmethod
    def _doc_text(doc: dict[str, Any]) -> str:
        keywords = " ".join(doc.get("keywords", []))
        return (
            f"{doc.get('law', '')} {doc.get('law_short', '')} "
            f"{doc.get('article', '')} {doc.get('title', '')} "
            f"{doc.get('content', '')} {keywords}"
        )

    def search(
        self,
        query: str,
        law_name: str = "all",
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        """Search statutes using hybrid word TF-IDF + char-ngram + keyword boost."""
        return self._search_docs(
            docs=self.articles,
            query=query,
            law_name=law_name,
            top_k=top_k,
            use_global_matrix=True,
        )

    def search_updates(self, query: str, top_k: int = 4) -> list[dict[str, Any]]:
        """Search decrees/updates in legal_updates.json."""
        if not self.updates:
            return []
        return self._search_docs(
            docs=self.updates,
            query=query,
            law_name="all",
            top_k=top_k,
            use_global_matrix=False,
        )

    def _search_docs(
        self,
        docs: list[dict[str, Any]],
        query: str,
        law_name: str,
        top_k: int,
        use_global_matrix: bool,
    ) -> list[dict[str, Any]]:
        if not docs or not query.strip():
            return []

        if use_global_matrix and self._word_vec is not None and self._char_vec is not None:
            q_word = self._word_vec.transform([query])
            q_char = self._char_vec.transform([query])
            word_sims = cosine_similarity(q_word, self._word_matrix).flatten()
            char_sims = cosine_similarity(q_char, self._char_matrix).flatten()
        else:
            corpus = [self._doc_text(d) for d in docs]
            w_vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
            c_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True)
            w_mat = w_vec.fit_transform(corpus)
            c_mat = c_vec.fit_transform(corpus)
            word_sims = cosine_similarity(w_vec.transform([query]), w_mat).flatten()
            char_sims = cosine_similarity(c_vec.transform([query]), c_mat).flatten()

        query_lower = query.lower()
        article_nums = set(_ARTICLE_RE.findall(query_lower))
        law_filter = law_name.strip().lower()

        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, doc in enumerate(docs):
            if law_filter and law_filter != "all":
                doc_law = doc.get("law", "").lower()
                doc_short = doc.get("law_short", "").lower()
                if law_filter not in doc_law and law_filter not in doc_short:
                    continue

            kws = [kw.lower() for kw in doc.get("keywords", [])]
            kw_hits = sum(1 for kw in kws if kw in query_lower)
            kw_boost = min(kw_hits / max(len(kws), 1), 1.0) * 0.25

            art_boost = 0.0
            if article_nums:
                doc_art_nums = set(_ARTICLE_RE.findall(doc.get("article", "").lower()))
                if article_nums & doc_art_nums:
                    art_boost = 0.35

            score = float(0.50 * word_sims[idx] + 0.35 * char_sims[idx] + kw_boost + art_boost)
            scored.append((score, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        results: list[dict[str, Any]] = []
        for score, doc in scored[:top_k]:
            results.append(
                {
                    "law": doc["law"],
                    "law_short": doc["law_short"],
                    "article": doc["article"],
                    "title": doc["title"],
                    "content": doc["content"],
                    "score": round(min(score, 1.0), 4),
                }
            )
        return results

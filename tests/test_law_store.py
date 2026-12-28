"""Coverage and version boundaries for the two evaluation sets."""

import json
from pathlib import Path

import pytest

from vn_contractguard.mcp_server.law_store import LawStore

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def store() -> LawStore:
    return LawStore()


@pytest.mark.parametrize("dataset", ["dataset_200.json", "hdld_raw_20/manifest.json"])
def test_expected_citations_resolve(store, dataset):
    rows = json.loads((ROOT / "eval" / dataset).read_text(encoding="utf-8"))
    keys = {key for row in rows for key in row["expected_citations"]}
    assert keys
    for key in sorted(keys):
        result = store.search(key, top_k=1)[0]
        assert f"{result['law_short']} - {result['article']}" == key


def test_historical_law_is_opt_in(store):
    matches = store.search("Điều 23 hợp đồng ký năm 2012", top_k=200)
    assert matches and not any(r.get("historical") for r in matches)
    old = store.search("Điều 23", law_name="BLLĐ 2012")[0]
    assert old["title"] == "Nội dung hợp đồng lao động"
    assert old["historical"] and old["effective_until"] == "2020-12-31"
    current = store.search("Điều 23", law_name="BLLĐ 2019")[0]
    assert current["title"] == "Hiệu lực của hợp đồng lao động"
    assert old["source_url"] != current["source_url"]


@pytest.mark.parametrize(
    "query, article",
    [
        ("phụ lục gia hạn hợp đồng", 22),
        ("ngày ký và hiệu lực hợp đồng", 23),
        ("địa điểm làm việc", 28),
        ("chấp nhận mọi điều động", 29),
        ("bán thời gian", 32),
        ("xử lý bồi thường thiệt hại", 130),
    ],
)
def test_labor_topics(store, query, article):
    hit = store.search(query, top_k=1)[0]
    assert (hit["law_short"], hit["article"]) == ("BLLĐ 2019", f"Điều {article}")
    assert "#page=" in hit["source_url"]
    assert hit["source_url"].startswith("https://congbaocdn.chinhphu.vn/")


def test_special_notice_period(store):
    hit = store.search("thời hạn báo trước công việc đặc thù")[0]
    assert (hit["law_short"], hit["article"]) == ("NĐ 145/2020/NĐ-CP", "Điều 7")


def test_full_catalog(store):
    keys = {(d["law_short"], d["article"]) for d in store.articles}
    assert len(keys) == len(store.articles)
    assert all(d["content"] and d["title"] and d["source_url"] for d in store.articles)
    for law, size in [("BLLĐ 2019", 220), ("BLDS 2015", 689), ("BLLĐ 2012", 242)]:
        assert all((law, f"Điều {n}") in keys for n in range(1, size + 1))
    assert ("LTM 2005", "Điều 102") not in keys
    assert ("LTM 2005", "Điều 324") in keys
    assert "thời hạn" in store.search("BLLĐ 2019 - Điều 22")[0]["content"]


@pytest.mark.parametrize(
    "law, article",
    [
        ("BLDS 2015", "Điều 689"),
        ("LTM 2005", "Điều 301"),
        ("Luật SHTT 2005", "Điều 12a"),
        ("Luật BHXH 2024", "Điều 2"),
        ("Luật BHXH 2014", "Điều 85"),
        ("NĐ 337/2025/NĐ-CP", "Điều 6"),
        ("NĐ 293/2025/NĐ-CP", "Điều 3"),
        ("NĐ 145/2020/NĐ-CP", "Điều 55"),
    ],
)
def test_specific_edition(store, law, article):
    hit = store.search(article, law_name=law, top_k=1)[0]
    assert (hit["law_short"], hit["article"]) == (law, article)
    assert hit["edition"] and hit["source_url"]


def test_non_labor_history_is_also_opt_in(store):
    hits = store.search("lương tối thiểu vùng", top_k=4000)
    assert not any(r.get("historical") for r in hits)
    assert store.search("Điều 3", "74/2024/NĐ-CP")[0]["historical"]


def test_no_substitute_for_missing_or_repealed_article(store):
    assert not store.search("LTM 2005 - Điều 102")
    assert not store.search("Điều 31", law_name="LTM 2005")
    assert not store.search("BLLĐ 2019 - Điều 999")
    assert not store.search("BLLĐ 2019 - Điều 23", law_name="BLLĐ 2012")


def test_every_published_reference_round_trips(store):
    for doc in store.articles:
        key = f"{doc['law_short']} - {doc['article']}"
        hit, = store.search(key)
        assert (hit["article"], hit["law_short"]) == (doc["article"], doc["law_short"])
        assert hit["content"] == doc["content"]

import math

import pytest

from skillfind.core import Index, analyze_field


def build(docs):
    return Index((k, {f: analyze_field(t) for f, t in fields.items()}, k) for k, fields in docs.items())


def score_of(results, key):
    return {r.key: r.score for r in results}[key]


def test_hand_computed_scores():
    idx = build({
        "a": {"name": "alpha", "description": "vacuum vacuum", "body": "x y"},
        "b": {"name": "beta", "description": "index", "body": "vacuum"},
    })
    results = idx.search(["vacuum"])
    # Field lengths: description a=2, b=1 (average 1.5); body a=2, b=1 (average 1.5).
    # a: description count 2, normalized by 1 - 0.75 + 0.75 * 2 / 1.5 = 1.25, weight 3 -> tf 4.8
    # b: body count 1, normalized by 1 - 0.75 + 0.75 * 1 / 1.5 = 0.75, weight 1 -> tf 4/3
    # Both documents contain the term: idf = ln(1 + (2 - 2 + 0.5) / (2 + 0.5)) = ln(1.2)
    idf = math.log(1.2)
    tf_a, tf_b = 4.8, 4.0 / 3.0
    assert score_of(results, "a") == pytest.approx(idf * tf_a * 2.2 / (tf_a + 1.2))
    assert score_of(results, "b") == pytest.approx(idf * tf_b * 2.2 / (tf_b + 1.2))
    assert [r.key for r in results] == ["a", "b"]


def test_each_field_is_normalized_by_its_own_length():
    long_body = " ".join("filler%d" % i for i in range(400))
    idx = build({
        "long": {"name": "vacuum", "body": long_body},
        "short": {"name": "vacuum", "body": "short"},
        "unrelated": {"name": "other", "body": "words"},
    })
    results = idx.search(["vacuum"])
    # A long body must not dilute a hit in the name.
    assert score_of(results, "long") == pytest.approx(score_of(results, "short"))


def test_common_term_weighs_less_than_rare_term():
    docs = {"d%d" % i: {"description": "common words here"} for i in range(5)}
    docs["rare"] = {"description": "rare words here"}
    idx = build(docs)
    results = idx.search(["common", "rare"])
    assert results[0].key == "rare"
    assert score_of(results, "rare") > score_of(results, "d0")


def test_repeated_term_saturates():
    docs = {}
    for count in (1, 2, 4, 8):
        words = ["vacuum"] * count + ["pad"] * (10 - count)
        docs["c%d" % count] = {"body": " ".join(words)}
    docs["none"] = {"body": " ".join(["pad"] * 10)}
    results = build(docs).search(["vacuum"])
    s = {count: score_of(results, "c%d" % count) for count in (1, 2, 4, 8)}
    assert s[1] < s[2] < s[4] < s[8]
    assert s[2] - s[1] > s[4] - s[2] > 0
    assert s[8] < 8 * s[1]


def test_name_outweighs_body():
    idx = build({
        "in_name": {"name": "vacuum", "body": "a b c"},
        "in_body": {"name": "other", "body": "vacuum b c"},
        "neither": {"name": "third", "body": "x y z"},
    })
    results = idx.search(["vacuum"])
    assert score_of(results, "in_name") > score_of(results, "in_body")


def test_custom_weights():
    docs = {
        "in_name": {"name": "vacuum", "body": "a b c"},
        "in_body": {"name": "other", "body": "vacuum b c"},
    }
    flat = Index(((k, {f: analyze_field(t) for f, t in v.items()}, k) for k, v in docs.items()),
                 weights={"name": 1.0, "body": 1.0})
    s = {r.key: r.score for r in flat.search(["vacuum"])}
    assert s["in_name"] == pytest.approx(s["in_body"])

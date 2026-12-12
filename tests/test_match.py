from skillfind.core import Index, analyze_field, parse_keywords


def index(docs):
    """docs: {key: {field: text}}"""
    return Index((k, {f: analyze_field(t) for f, t in fields.items()}, k) for k, fields in docs.items())


def keys(results):
    return [r.key for r in results]


def test_cjk_keyword_matches_as_substring():
    idx = index({
        "vacuum": {"description": "回收死元组与表膨胀"},
        "tuple": {"description": "元组的序列化"},
        "other": {"description": "生成报表"},
    })
    assert keys(idx.search(["死元组"])) == ["vacuum"]
    assert set(keys(idx.search(["元组"]))) == {"vacuum", "tuple"}


def test_single_cjk_character():
    idx = index({"lock": {"body": "排查表锁等待"}, "mirror": {"body": "镜像同步"}})
    assert keys(idx.search(["锁"])) == ["lock"]
    assert idx.search(["镜锁"]) == []


def test_cjk_substring_counts_occurrences():
    field = analyze_field("锁 锁 锁")
    idx = Index([("a", {"body": field}, None)])
    term = parse_keywords(["锁"])[0]
    assert idx.combined_tf(idx.docs[0][1], term) > idx.combined_tf(
        Index([("b", {"body": analyze_field("锁 x x")}, None)]).docs[0][1], term)


def test_mixed_cjk_and_latin_keyword():
    idx = index({"translate": {"description": "用AI翻译文档"}, "other": {"description": "AI 工具清单"}})
    assert keys(idx.search(["ai翻译"])) == ["translate"]
    assert keys(idx.search(["ＡＩ翻译"])) == ["translate"]


def test_cjk_matching_ignores_whitespace_on_both_sides():
    idx = index({
        "tone": {"description": "去 AI 味：改写成自然的说法"},
        "tuple": {"body": "回收死　元组"},
        "other": {"description": "AI 工具清单"},
    })
    assert keys(idx.search(["去AI味"])) == ["tone"]
    assert keys(idx.search(["死元组"])) == ["tuple"]


def test_latin_matching_still_respects_spaces():
    idx = index({"split": {"description": "cata log"}, "whole": {"description": "catalog"}})
    assert keys(idx.search(["catalog"])) == ["whole"]
    assert set(keys(idx.search(["log"]))) == {"split"}


def test_nfkc_folds_width_and_case():
    idx = index({"pdf": {"description": "Extract text from PDF files"}, "kana": {"description": "カタカナの辞書"}})
    assert keys(idx.search(["ＰＤＦ"])) == ["pdf"]
    assert keys(idx.search(["ｶﾀｶﾅ"])) == ["kana"]


def test_latin_keywords_match_whole_words():
    idx = index({"cat": {"description": "Browse the catalog"}, "log": {"description": "Rotate the log files"}})
    assert keys(idx.search(["log"])) == ["log"]


def test_plural_folds_to_singular():
    idx = index({"a": {"description": "list installed skills"}})
    assert keys(idx.search(["skill"])) == ["a"]
    assert keys(idx.search(["Skills"])) == ["a"]


def test_latin_keyword_with_punctuation_splits_into_words():
    terms = parse_keywords(["Brazil-Build", "  --json  "])
    assert [t.value for t in terms] == ["brazil", "build", "json"]


def test_matched_reports_keywords_as_given():
    idx = index({"a": {"name": "pdf-tools", "description": "表锁"}})
    result = idx.search(["PDF", "锁", "missing"])[0]
    assert result.matched == ["PDF", "锁"]


def test_no_terms_no_results():
    idx = index({"a": {"description": "anything"}})
    assert idx.search(["--", "!!"]) == []
    assert idx.search([]) == []


def test_ties_break_by_key():
    idx = index({"b": {"description": "same"}, "a": {"description": "same"}})
    assert keys(idx.search(["same"])) == ["a", "b"]

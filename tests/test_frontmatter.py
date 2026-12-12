from skillfind import frontmatter, reader


def fm(text):
    fields, body, problems = frontmatter.split(text)
    return fields, body, problems


def test_plain_values_and_body():
    fields, body, problems = fm("---\nname: alpha\ndescription: Does one thing\n---\n# Title\ntext\n")
    assert fields == {"name": "alpha", "description": "Does one thing"}
    assert body == "# Title\ntext\n"
    assert problems == []


def test_folded_block_scalar():
    fields, _, _ = fm("---\ndescription: >-\n  first line\n  second line\nname: a\n---\n")
    assert fields["description"] == "first line second line"
    assert fields["name"] == "a"


def test_literal_block_scalar_with_indicators():
    fields, _, _ = fm("---\ndescription: |+2\n  one\n\n  two\n---\n")
    assert fields["description"] == "one\n\ntwo"


def test_plain_value_continued_on_indented_lines():
    fields, _, _ = fm("---\ndescription: starts here\n  and goes on\n  and ends\nname: x\n---\n")
    assert fields["description"] == "starts here and goes on and ends"


def test_double_quotes_with_escapes_and_colon():
    fields, _, _ = fm('---\ndescription: "Run: \\"build\\" then\\ttest"\n---\n')
    assert fields["description"] == 'Run: "build" then\ttest'


def test_single_quotes_with_doubled_quote():
    fields, _, _ = fm("---\nname: 'it''s here'\n---\n")
    assert fields["name"] == "it's here"


def test_quoted_value_spanning_lines():
    fields, _, problems = fm('---\ndescription: "one\n  two"\n---\n')
    assert fields["description"] == "one two"
    assert problems == []


def test_booleans_and_numbers_stay_text():
    fields, _, _ = fm("---\ndescription: yes\ndisable-model-invocation: true\nversion: 2\n---\n")
    assert fields == {"description": "yes", "disable-model-invocation": "true", "version": "2"}


def test_trailing_comment_removed_from_plain_value():
    fields, _, _ = fm("---\nname: alpha # the first one\ndescription: keeps a#hash\n---\n")
    assert fields["name"] == "alpha"
    assert fields["description"] == "keeps a#hash"


def test_byte_order_mark_and_crlf():
    fields, body, problems = fm("﻿---\r\nname: alpha\r\ndescription: >\r\n  a\r\n  b\r\n---\r\nbody\r\n")
    assert fields == {"name": "alpha", "description": "a b"}
    assert body == "body\n"
    assert problems == []


def test_nested_mapping_folds_into_text():
    fields, _, problems = fm("---\nname: a\nmetadata:\n  owner: team\n  tags: [x, y]\n---\n")
    assert fields["name"] == "a"
    assert "owner" in fields["metadata"]
    assert problems == []


def test_unreadable_line_is_reported_and_rest_kept():
    fields, _, problems = fm("---\nname: a\nthis is not yaml\ndescription: d\n---\n")
    assert fields == {"name": "a", "description": "d"}
    assert len(problems) == 1 and "line 2" in problems[0]


def test_unclosed_frontmatter_is_reported():
    fields, body, problems = fm("---\nname: a\ndescription: d\n")
    assert fields == {}
    assert "name: a" in body
    assert problems


def test_no_frontmatter():
    assert fm("# Just a title\n") == ({}, "# Just a title\n", [])


def test_skill_with_broken_frontmatter_is_still_listed(tmp_path, make_skill):
    path = make_skill(tmp_path / "broken-skill", raw="---\nname: broken-skill\ndescription: tidy up logs\n")
    listings, _ = reader.collect(roots=[str(tmp_path)])
    entries, problems = reader.build_entries(listings)
    assert problems == []
    assert len(entries) == 1
    key, features, payload = entries[0]
    assert payload["name"] == "broken-skill"  # falls back to the directory name
    assert payload["path"] == path
    assert payload["warnings"]
    assert features["body"]["terms"].get("tidy") == 1

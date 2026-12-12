import json
import os

import pytest

from skillfind import reader, store


def entries_for(**kwargs):
    listings, problems = reader.collect(**kwargs)
    entries, bad = reader.build_entries(listings, store.cache_dir())
    return entries, problems + bad


def by_name(entries):
    return {payload["name"]: (features, payload) for _key, features, payload in entries}


def test_headings_skip_code_fences_and_comments():
    headings, body = reader.split_markdown(
        "# Real heading\n```bash\n# not a heading\n```\n~~~~\n## also not\n~~~~\n## Second ##\n<!-- hidden note -->\n")
    assert headings == ["Real heading", "Second"]
    assert "hidden" not in body


def test_comment_text_is_not_searchable(tmp_path, make_skill):
    make_skill(tmp_path / "a", name="a", description="d", body="<!-- secretword -->\nvisible\n")
    entries, _ = entries_for(roots=[str(tmp_path)])
    features, _ = by_name(entries)["a"]
    assert "secretword" not in features["body"]["text"]
    assert features["body"]["terms"].get("visible") == 1


def test_catalog_names_paths_and_invoke(tmp_path, make_skill):
    make_skill(tmp_path / "skills" / "one", name="one", description="first")
    make_skill(tmp_path / "skills" / "two", name="two", description="second")
    catalog = tmp_path / "list.json"
    catalog.write_text(json.dumps([
        {"name": "Listed One", "path": "skills/one/SKILL.md", "invoke": "pack:one"},
        {"path": str(tmp_path / "skills" / "two")},
        {"name": "no path"},
    ]), encoding="utf-8")
    entries, problems = entries_for(catalogs=[str(catalog)])
    names = by_name(entries)
    assert set(names) == {"pack:one", "two"}
    assert names["pack:one"][1]["path"].endswith(os.path.join("skills", "one", "SKILL.md"))
    assert names["pack:one"][0]["name"]["terms"].get("listed") == 1
    assert any("entry 2" in p for p in problems)


def test_catalog_object_with_skills_key(tmp_path, make_skill):
    make_skill(tmp_path / "skills" / "one", name="one", description="first")
    catalog = tmp_path / "list.json"
    catalog.write_text(json.dumps({"format": 1, "agent": "any", "fits": False,
                                   "skills": [{"name": "one", "path": str(tmp_path / "skills" / "one" / "SKILL.md")}]}),
                       encoding="utf-8")
    entries, problems = entries_for(catalogs=[str(catalog)])
    assert list(by_name(entries)) == ["one"] and problems == []
    catalog.write_text(json.dumps({"skills": "not a list"}), encoding="utf-8")
    entries, problems = entries_for(catalogs=[str(catalog)])
    assert entries == [] and problems


def test_same_file_from_catalog_and_root_is_listed_once(tmp_path, make_skill):
    make_skill(tmp_path / "s" / "one", name="one", description="first")
    catalog = tmp_path / "list.json"
    catalog.write_text(json.dumps([{"name": "one", "path": str(tmp_path / "s" / "one" / "SKILL.md")}]),
                       encoding="utf-8")
    entries, _ = entries_for(catalogs=[str(catalog)], roots=[str(tmp_path / "s")])
    assert len(entries) == 1


def test_missing_file_is_reported(tmp_path):
    catalog = tmp_path / "list.json"
    catalog.write_text(json.dumps([{"name": "gone", "path": str(tmp_path / "gone" / "SKILL.md")}]),
                       encoding="utf-8")
    entries, problems = entries_for(catalogs=[str(catalog)])
    assert entries == []
    assert any("not found" in p for p in problems)


def test_walk_skips_helper_and_hidden_dirs(tmp_path, make_skill):
    make_skill(tmp_path / "a", name="a", description="d")
    make_skill(tmp_path / "a" / "references" / "inner", name="inner", description="d")
    make_skill(tmp_path / ".hidden" / "b", name="b", description="d")
    make_skill(tmp_path / "group" / "c", name="c", description="d")
    found = reader.find_skill_files(str(tmp_path))
    assert sorted(os.path.basename(os.path.dirname(p)) for p in found) == ["a", "c"]


def _symlink(target, link):
    try:
        os.symlink(str(target), str(link), target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symbolic links are not available here")


def test_symlinked_skill_dir_is_followed(tmp_path, make_skill):
    make_skill(tmp_path / "elsewhere" / "linked", name="linked", description="d")
    (tmp_path / "root").mkdir()
    _symlink(tmp_path / "elsewhere" / "linked", tmp_path / "root" / "linked")
    found = reader.find_skill_files(str(tmp_path / "root"))
    assert found == [str(tmp_path / "root" / "linked" / "SKILL.md")]


def test_symlink_loop_terminates(tmp_path, make_skill):
    root = tmp_path / "root"
    make_skill(root / "x", name="x", description="d")
    _symlink(root, root / "x" / "loop")
    _symlink(root / "x", root / "again")
    found = reader.find_skill_files(str(root))
    assert len(found) == 1

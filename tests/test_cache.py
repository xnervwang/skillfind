import io
import json
import os
import stat

import pytest

from skillfind import cli, core, reader, store


@pytest.fixture
def counted(monkeypatch):
    """Count calls to reader.read_skill, the only place a SKILL.md is parsed."""
    calls = []
    original = reader.read_skill

    def wrapper(path):
        calls.append(path)
        return original(path)

    monkeypatch.setattr(reader, "read_skill", wrapper)
    return calls


def run(roots=(), catalogs=()):
    listings, _ = reader.collect(catalogs, roots)
    return reader.build_entries(listings, store.cache_dir())[0]


def rewrite(path, text):
    before = os.stat(path).st_mtime_ns
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    os.utime(path, ns=(before + 10 ** 9, before + 10 ** 9))


def cached_paths():
    data = store.load_json(os.path.join(store.cache_dir(), store.ContentCache.FILE))
    return set(data["files"])


def test_unchanged_files_are_not_read_again(tmp_path, make_skill, counted):
    make_skill(tmp_path / "s" / "a", name="a", description="first")
    make_skill(tmp_path / "s" / "b", name="b", description="second")
    run(roots=[str(tmp_path / "s")])
    assert len(counted) == 2
    run(roots=[str(tmp_path / "s")])
    assert len(counted) == 2


def test_changed_file_is_read_again(tmp_path, make_skill, counted):
    path = make_skill(tmp_path / "s" / "a", name="a", description="first")
    run(roots=[str(tmp_path / "s")])
    rewrite(path, "---\nname: a\ndescription: replaced text\n---\n")
    entries = run(roots=[str(tmp_path / "s")])
    assert len(counted) == 2
    assert entries[0][2]["description"] == "replaced text"


def test_lists_do_not_evict_each_other(tmp_path, make_skill, counted):
    make_skill(tmp_path / "one" / "a", name="a", description="first")
    make_skill(tmp_path / "two" / "b", name="b", description="second")
    run(roots=[str(tmp_path / "one")])
    run(roots=[str(tmp_path / "two")])
    assert len(cached_paths()) == 2
    run(roots=[str(tmp_path / "one")])
    assert len(counted) == 2


def test_entries_for_deleted_files_are_dropped(tmp_path, make_skill):
    keep = make_skill(tmp_path / "s" / "keep", name="keep", description="d")
    gone = make_skill(tmp_path / "s" / "gone", name="gone", description="d")
    run(roots=[str(tmp_path / "s")])
    os.remove(gone)
    run(roots=[str(tmp_path / "s")])
    assert cached_paths() == {os.path.realpath(keep)}


def test_names_come_from_the_listing_not_the_cache(tmp_path, make_skill):
    make_skill(tmp_path / "s" / "a", name="a", description="d")
    path = str(tmp_path / "s" / "a" / "SKILL.md")
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_text(json.dumps([{"name": "x:a", "path": path}]), encoding="utf-8")
    second.write_text(json.dumps([{"name": "y:a", "path": path}]), encoding="utf-8")
    assert run(catalogs=[str(first)])[0][2]["name"] == "x:a"
    assert run(catalogs=[str(second)])[0][2]["name"] == "y:a"


def test_other_cache_versions_are_ignored(tmp_path, make_skill, counted):
    make_skill(tmp_path / "s" / "a", name="a", description="d")
    run(roots=[str(tmp_path / "s")])
    path = os.path.join(store.cache_dir(), store.ContentCache.FILE)
    data = store.load_json(path)
    data["analyzer"] = core.ANALYZER_VERSION + 1
    store.save_json(path, data)
    run(roots=[str(tmp_path / "s")])
    assert len(counted) == 2


def test_no_cache_when_nothing_is_writable(tmp_path, make_skill, monkeypatch):
    blocker = tmp_path / "a-file"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setenv("SKILLFIND_CACHE_DIR", str(blocker / "sub"))
    assert store.cache_dir() is None
    make_skill(tmp_path / "s" / "a", name="a", description="d")
    listings, _ = reader.collect(roots=[str(tmp_path / "s")])
    entries, problems = reader.build_entries(listings, None)
    assert len(entries) == 1 and problems == []


def test_search_works_when_no_temporary_directory_exists(tmp_path, make_skill, monkeypatch):
    blocker = tmp_path / "a-file"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.delenv("SKILLFIND_CACHE_DIR")
    monkeypatch.setattr(store, "_platform_cache_base", lambda: str(blocker))

    def no_tempdir():
        raise FileNotFoundError("No usable temporary directory found")

    monkeypatch.setattr(store.tempfile, "gettempdir", no_tempdir)
    assert store.cache_dir() is None
    make_skill(tmp_path / "s" / "pdf-tools", name="pdf-tools", description="Extract text from PDF files")
    out, err = io.StringIO(), io.StringIO()
    assert cli.main(["--root", str(tmp_path / "s"), "pdf"], out=out, err=err) == 0
    assert "1. pdf-tools" in out.getvalue() and err.getvalue() == ""
    assert sorted(os.listdir(str(tmp_path))) == ["a-file", "s"]


@pytest.mark.skipif(not hasattr(os, "geteuid"), reason="POSIX ownership and permission bits")
def test_temporary_fallback_must_be_private(tmp_path):
    shared = tmp_path / "shared"
    shared.mkdir()
    os.chmod(str(shared), 0o755)
    assert not store.private_dir_ok(str(shared))
    os.chmod(str(shared), stat.S_IRWXU)
    assert store.private_dir_ok(str(shared))

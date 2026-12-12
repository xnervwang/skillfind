import io
import json
import os

import pytest

from skillfind import cli, store


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(args), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture
def library(tmp_path, make_skill):
    root = tmp_path / "skills"
    make_skill(root / "pdf-tools", name="pdf-tools", description="Extract text and tables from PDF files")
    make_skill(root / "log-rotate", name="log-rotate", description="Rotate and compress log files",
               body="# Usage\nRun it nightly.\n")
    make_skill(root / "skillfind", name="skillfind", description="Find skills for a task")
    return root


def test_text_output(library):
    code, out, err = run("--root", str(library), "pdf", "tables")
    assert code == 0 and err == ""
    lines = out.splitlines()
    assert lines[1].startswith("1. pdf-tools  (score ")
    assert lines[2].strip().endswith(os.path.join("pdf-tools", "SKILL.md"))
    assert "matched: pdf, tables" in out


def test_json_output_and_k(library):
    code, out, _ = run("--root", str(library), "--json", "-k", "1", "files")
    data = json.loads(out)
    assert data["total"] == 2  # skillfind's own skill is left out
    assert len(data["results"]) == 1
    assert set(data["results"][0]) >= {"name", "path", "description", "score", "matched", "warnings"}


def test_own_skill_is_excluded_by_default(library):
    _, out, _ = run("--root", str(library), "--json", "skills", "task")
    assert all(r["name"] != "skillfind" for r in json.loads(out)["results"])


def test_exclude_from_option_and_config(library, tmp_path):
    _, out, _ = run("--root", str(library), "--json", "--exclude", "pdf-tools", "files")
    assert [r["name"] for r in json.loads(out)["results"]] == ["log-rotate"]
    (tmp_path / "config.json").write_text(json.dumps({"exclude": ["log-rotate"]}), encoding="utf-8")
    _, out, _ = run("--root", str(library), "--json", "files")
    assert [r["name"] for r in json.loads(out)["results"]] == ["pdf-tools"]


def test_catalog_invoke_name_is_shown(library, tmp_path):
    catalog = tmp_path / "list.json"
    catalog.write_text(json.dumps([{"name": "pdf-tools", "path": str(library / "pdf-tools"),
                                    "invoke": "docs:pdf-tools"}]), encoding="utf-8")
    _, out, _ = run("--catalog", str(catalog), "pdf")
    assert "1. docs:pdf-tools" in out


def test_no_match(library):
    code, out, _ = run("--root", str(library), "nothinglikethis")
    assert code == 0 and "No skill matched." in out


def test_usage_errors(library):
    with pytest.raises(SystemExit):
        run("pdf")
    with pytest.raises(SystemExit):
        run("--root", str(library))


def test_searches_are_logged_and_shown(library):
    run("--root", str(library), "pdf")
    run("--root", str(library), "--no-log", "log")
    _, out, _ = run("--recent", "5")
    assert "pdf" in out and "pdf-tools" in out
    assert len(store.read_log(store.cache_dir())) == 1


def test_logging_can_be_switched_off(library, monkeypatch):
    monkeypatch.setenv("SKILLFIND_NO_LOG", "1")
    run("--root", str(library), "pdf")
    assert store.read_log(store.cache_dir()) == []


def test_log_keeps_only_the_last_entries(tmp_path):
    directory = str(tmp_path / "logdir")
    os.makedirs(directory)
    for n in range(5):
        store.append_log(directory, ["k%d" % n], [{"name": "s", "score": 1.0}], limit=3)
    assert [e["keywords"] for e in store.read_log(directory)] == [["k2"], ["k3"], ["k4"]]

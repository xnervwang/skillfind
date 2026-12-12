# skillfind

Give it a list of skills and a few keywords; it returns the skills that match best.

- Input: SKILL.md files, either from a JSON skill list or from directories.
- Output: the top results with name, path, description, matched keywords and score.
- Pure Python standard library, Python 3.7 or later. No dependencies, no network.
- It does not know which agents exist or which skills an agent can use. The caller decides that and passes the list.

## Run

```bash
git clone https://github.com/xnervwang/skillfind.git
cd skillfind
python3 -m skillfind --root ./skills pdf tables
python3 -m skillfind --catalog skills.json -k 10 --json 回收 死元组 vacuum
```

From another directory, put the clone on `PYTHONPATH`: `PYTHONPATH=/path/to/skillfind python3 -m skillfind ...`.

## Options

| Option | Meaning |
|---|---|
| `KEYWORD ...` | Keywords. Each argument may hold several, separated by spaces. |
| `--catalog FILE` | JSON skill list (see below). Repeatable. |
| `--root DIR` | Directory searched for `SKILL.md` files. Repeatable; can be combined with `--catalog`. |
| `-k N` | Number of results (default 5). |
| `--json` | Print `{"keywords", "total", "results": [...]}` instead of text. |
| `--exclude NAME` | Leave a skill out. Repeatable. |
| `--no-cache` | Read every file and write no cache. |
| `--no-log` | Leave this search out of the search log. |
| `--recent N` | Print the last N logged searches and exit. |

## Skill list format

```json
[
  {"name": "pdf-tools", "path": "/abs/path/pdf-tools/SKILL.md"},
  {"name": "docs:pdf-tools", "path": "relative/dir/pdf-tools", "invoke": "docs:pdf-tools"}
]
```

- `path`: a `SKILL.md` or the directory that holds it. Relative paths are taken from the list file's directory.
- `name`: the name to show and to match. If missing, the frontmatter `name` is used, then the directory name.
- `invoke`: optional. When present it is shown instead of `name`; use it for the name the agent calls.
- The same file listed twice, or found both in a list and under a `--root`, is searched once.
- The file may also be an object whose `"skills"` key holds the list; its other keys are ignored.

## Matching

- Keywords and skill text are both NFKC-normalized and lower-cased, so full-width letters and half-width kana match their usual forms.
- A keyword that contains a CJK character (Chinese, Japanese kana, Korean) is matched as a substring of the field text, and every occurrence counts. No word segmentation is done: `死元组` matches `回收死元组`, and `锁` matches `表锁`. Whitespace is removed from both the keyword and the field text before this comparison, so `去AI味` matches `去 AI 味`.
- Any other keyword is split into words (`[a-z0-9]+`) and each word must match a whole word. A plural longer than four letters matches its singular (`skills` matches `skill`).
- Four fields are searched: the name, the frontmatter `description`, the Markdown headings, and the body.
- HTML comments are removed before matching. Headings inside fenced code blocks are not counted as headings.

## Ranking

BM25F with `k1 = 1.2` and `b = 0.75`:

- each field's term count is normalized by that field's length against the average length of the same field;
- the normalized counts are weighted name 4, description 3, headings 2, body 1, summed, and saturated once;
- IDF is `ln(1 + (N - df + 0.5) / (df + 0.5))`, where `df` is the number of skills the term appears in.

Scores only order the results of one search; they are not comparable between searches.

## Frontmatter

- Read by a small built-in parser: plain values, values continued on indented lines, `>` and `|` block scalars, single and double quotes, comments, a byte order mark and CRLF line endings.
- Values are kept as text (`true` stays `"true"`).
- A file whose frontmatter cannot be read is still searched; the result carries a `note:` line (`warnings` in JSON).

## Cache, log and configuration

| What | Where |
|---|---|
| Cache (`content.json`) and search log (`searches.jsonl`) | Linux: `$XDG_CACHE_HOME/skillfind` or `~/.cache/skillfind`; macOS: `~/Library/Caches/skillfind`; Windows: `%LOCALAPPDATA%\skillfind` |
| Fallback when that is not writable | `skillfind-<user>` in the system temporary directory, used only if it is owned by the current user and closed to others; otherwise nothing is cached or logged |
| Configuration | Linux and macOS: `$XDG_CONFIG_HOME/skillfind/config.json` or `~/.config/skillfind/config.json`; Windows: `%APPDATA%\skillfind\config.json` |

- The cache keeps each parsed `SKILL.md` by real path and reuses it while the file's size and modification time stay the same. An entry is removed only when its file no longer exists, so searching different lists never evicts each other's entries.
- Cache files are written to a temporary file and renamed into place.
- The log keeps the time, the keywords, and the names and scores of the top results, up to the last 1000 searches.
- `config.json` accepts `{"exclude": ["name", ...]}`. A skill named `skillfind` is always left out.

| Environment variable | Effect |
|---|---|
| `SKILLFIND_NO_LOG=1` | Never write the search log. |
| `SKILLFIND_CACHE_DIR` | Use this directory for the cache and the log. |
| `SKILLFIND_CONFIG` | Read the configuration from this file. |

## Use as a library

```python
from skillfind.core import Index, analyze_field

entries = [
    ("a", {"name": analyze_field("pdf-tools"), "description": analyze_field("Extract text from PDF")}, {"id": "a"}),
    ("b", {"name": analyze_field("log-rotate"), "body": analyze_field("Rotate log files")}, {"id": "b"}),
]
for result in Index(entries).search(["pdf"], k=5):
    print(result.key, result.score, result.matched, result.payload)
```

`skillfind.reader.collect` and `skillfind.reader.build_entries` turn skill lists and directories into these entries, with the cache.

## Tests

```bash
python3 -m pytest
```

The tests use only small skills created on the fly.

## License

MIT

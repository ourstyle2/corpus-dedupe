# corpus-dedupe

A small command line tool for finding paragraphs that are almost the same. It turns each paragraph into shingle hashes, compares them with Jaccard similarity, and keeps the first paragraph it sees. This is useful before training or indexing a text corpus.

## Quick start

Put a few `.txt` or `.md` files under `corpus/`, then run:

```sh
python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9
```

The command prints a short summary. Add `--json report.json` to save the duplicate list, or `--write-dir clean/` to copy only the kept paragraphs into a new tree.

## Options

| Flag | Default | What it does |
| --- | --- | --- |
| `corpus` | required | File or directory to scan. Directories are read recursively. |
| `--shingle N` | `5` | Number of words in each shingle. Must be at least 1. |
| `--threshold F` | `0.9` | Jaccard score needed to call a paragraph a near duplicate. Range is greater than 0 up to 1. |
| `--json PATH` | off | Write a JSON report with the duplicate pairs. |
| `--write-dir PATH` | off | Write kept paragraphs to this directory, grouped by source file. |
| `--quiet` | off | Do not print the text summary. |
| `-h`, `--help` | | Show the built-in help text. |

Only `.txt` and `.md` files are read. Blank-line separated blocks become paragraphs. A paragraph with no words is skipped. The `--write-dir` option mirrors relative paths and only writes files that have at least one kept paragraph.

## Sample input

`corpus/intro.txt`:

```text
Shingle hashes turn a paragraph into a set of short word windows.
Near duplicate paragraphs share most of those windows.
```

`corpus/notes.md`:

```text
Shingle hashes turn a paragraph into a set of short word windows!
Near duplicate paragraphs share most of those windows.
A separate note can still be kept.
```

## Sample output

```text
Scanned 3 paragraphs across 2 files
Kept 2, removed 1 near-duplicate
  corpus/notes.md #1 -> corpus/intro.txt #1 (0.92)
```

The JSON report uses the same information with `path`, `paragraph`, `duplicate_of`, `duplicate_of_paragraph`, and `score` fields.

## Exit codes

- `0`: the scan finished.
- `2`: invalid arguments, such as a shingle size below 1 or a threshold outside the allowed range.

## Tests

```sh
python -m unittest discover -s tests -v
```

The tests use temporary directories and do not need network access.

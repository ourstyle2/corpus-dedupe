"""Core near-duplicate detection for corpusdedupe."""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

TEXT_SUFFIXES = {'.txt', '.md'}
_WORD_RE = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)?")
_PARAGRAPH_RE = re.compile(r'\n\s*\n')


@dataclass(frozen=True)
class Paragraph:
    doc_id: int
    path: str
    ordinal: int
    text: str
    words: tuple[str, ...]
    shingles: frozenset[str]


@dataclass(frozen=True)
class Duplicate:
    path: str
    ordinal: int
    duplicate_of_path: str
    duplicate_of_ordinal: int
    score: float


def normalize_words(text: str) -> tuple[str, ...]:
    '''Return lowercase word tokens in the order they appear.'''
    return tuple(_WORD_RE.findall(text.lower()))


def shingle_hashes(words: Iterable[str], size: int) -> frozenset[str]:
    '''Hash every word window of size and return the unique hashes.'''
    if size < 1:
        raise ValueError('shingle size must be at least 1')
    tokens = tuple(words)
    if not tokens:
        return frozenset()
    if len(tokens) <= size:
        windows = [tokens]
    else:
        windows = [tokens[index:index + size] for index in range(len(tokens) - size + 1)]
    return frozenset(
        hashlib.blake2b(' '.join(window).encode('utf-8'), digest_size=8).hexdigest()
        for window in windows
    )


def jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    '''Return the Jaccard similarity of two shingle sets.'''
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    overlap = len(left & right)
    union = len(left) + len(right) - overlap
    return overlap / union


def split_paragraphs(text: str) -> list[str]:
    '''Split text on blank lines and drop empty blocks.'''
    return [block.strip() for block in _PARAGRAPH_RE.split(text) if block.strip()]


def iter_files(root: Path) -> Iterator[Path]:
    '''Yield text files under root in a stable order.'''
    if root.is_file():
        if root.suffix.lower() in TEXT_SUFFIXES:
            yield root
        return
    if not root.exists():
        raise FileNotFoundError(root)
    for path in sorted(root.rglob('*')):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def load_paragraphs(root: Path, shingle_size: int) -> Iterator[Paragraph]:
    '''Read paragraphs from a file or directory tree.'''
    doc_id = 0
    for path in iter_files(root):
        text = path.read_text(encoding='utf-8', errors='replace')
        for ordinal, block in enumerate(split_paragraphs(text), start=1):
            words = normalize_words(block)
            if not words:
                continue
            yield Paragraph(
                doc_id=doc_id,
                path=str(path),
                ordinal=ordinal,
                text=block,
                words=words,
                shingles=shingle_hashes(words, shingle_size),
            )
            doc_id += 1


class SQLiteShingleIndex:
    '''In-memory postings table used to find plausible matches.'''

    def __init__(self, threshold: float) -> None:
        if not 0.0 < threshold <= 1.0:
            raise ValueError('threshold must be greater than 0 and at most 1')
        self._threshold = threshold
        self._db = sqlite3.connect(':memory:')
        self._db.execute(
            'CREATE TABLE postings ('
            'shingle TEXT NOT NULL, doc_id INTEGER NOT NULL, '
            'PRIMARY KEY (shingle, doc_id)) WITHOUT ROWID'
        )

    def add(self, doc_id: int, shingles: frozenset[str]) -> None:
        self._db.executemany(
            'INSERT OR IGNORE INTO postings (shingle, doc_id) VALUES (?, ?)',
            [(shingle, doc_id) for shingle in shingles],
        )

    def candidates(self, shingles: frozenset[str]) -> list[tuple[int, int]]:
        if not shingles:
            return []
        minimum = max(1, math.ceil(self._threshold * len(shingles)))
        placeholders = ', '.join('?' for _ in shingles)
        rows = self._db.execute(
            'SELECT doc_id, COUNT(*) FROM postings '
            f'WHERE shingle IN ({placeholders}) '
            'GROUP BY doc_id HAVING COUNT(*) >= ? ORDER BY doc_id',
            (*shingles, minimum),
        ).fetchall()
        return [(int(row[0]), int(row[1])) for row in rows]

    def close(self) -> None:
        self._db.close()


class Deduper:
    '''Track paragraphs and report ones that look near-duplicate.'''

    def __init__(self, shingle_size: int = 5, threshold: float = 0.9) -> None:
        if shingle_size < 1:
            raise ValueError('shingle size must be at least 1')
        self._threshold = threshold
        self._index = SQLiteShingleIndex(threshold)
        self._seen: list[Paragraph] = []

    def add(self, paragraph: Paragraph) -> Duplicate | None:
        if paragraph.doc_id != len(self._seen):
            raise ValueError('paragraph ids must be added in order')
        best: tuple[Paragraph, float] | None = None
        for candidate_id, _overlap in self._index.candidates(paragraph.shingles):
            candidate = self._seen[candidate_id]
            score = jaccard(paragraph.shingles, candidate.shingles)
            if score >= self._threshold and (best is None or score > best[1]):
                best = (candidate, score)
        self._index.add(paragraph.doc_id, paragraph.shingles)
        self._seen.append(paragraph)
        if best is None:
            return None
        return Duplicate(
            path=paragraph.path,
            ordinal=paragraph.ordinal,
            duplicate_of_path=best[0].path,
            duplicate_of_ordinal=best[0].ordinal,
            score=best[1],
        )

    def close(self) -> None:
        self._index.close()


def deduplicate(root: Path, shingle_size: int = 5, threshold: float = 0.9) -> tuple[list[Paragraph], list[Duplicate]]:
    '''Return kept paragraphs and duplicate records for root.'''
    deduper = Deduper(shingle_size=shingle_size, threshold=threshold)
    kept: list[Paragraph] = []
    duplicates: list[Duplicate] = []
    try:
        for paragraph in load_paragraphs(root, shingle_size):
            duplicate = deduper.add(paragraph)
            if duplicate is None:
                kept.append(paragraph)
            else:
                duplicates.append(duplicate)
    finally:
        deduper.close()
    return kept, duplicates

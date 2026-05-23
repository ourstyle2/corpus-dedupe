import tempfile
import unittest
from pathlib import Path

from corpusdedupe.dedupe import (
    Deduper,
    jaccard,
    load_paragraphs,
    normalize_words,
    shingle_hashes,
    split_paragraphs,
)


class TextHelpersTest(unittest.TestCase):
    def test_normalize_words_lowercases_and_drops_punctuation(self):
        self.assertEqual(normalize_words('STOP, now!'), ('stop', 'now'))

    def test_shingle_hashes_are_stable(self):
        first = shingle_hashes(('a', 'b', 'c'), 2)
        second = shingle_hashes(('a', 'b', 'c'), 2)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)

    def test_short_paragraph_still_gets_one_shingle(self):
        self.assertEqual(len(shingle_hashes(('one',), 5)), 1)

    def test_jaccard_handles_disjoint_sets(self):
        self.assertEqual(jaccard(frozenset({'a'}), frozenset({'b'})), 0.0)

    def test_split_paragraphs_ignores_blank_blocks(self):
        self.assertEqual(split_paragraphs('one\n\n\n two \n\n'), ['one', 'two'])


class DeduperTest(unittest.TestCase):
    def test_near_duplicate_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('alpha beta gamma delta', encoding='utf-8')
            (root / 'b.txt').write_text('alpha beta gamma delta extra', encoding='utf-8')
            paragraphs = list(load_paragraphs(root, 2))
            deduper = Deduper(shingle_size=2, threshold=0.5)
            try:
                self.assertIsNone(deduper.add(paragraphs[0]))
                duplicate = deduper.add(paragraphs[1])
            finally:
                deduper.close()
        self.assertIsNotNone(duplicate)
        self.assertGreaterEqual(duplicate.score, 0.5)


if __name__ == '__main__':
    unittest.main()

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from corpusdedupe.cli import main


class CliTest(unittest.TestCase):
    def test_main_writes_json_and_clean_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'corpus'
            root.mkdir()
            (root / 'a.txt').write_text('one two three four five', encoding='utf-8')
            (root / 'b.txt').write_text('one two three four five', encoding='utf-8')
            report = Path(tmp) / 'report.json'
            clean = Path(tmp) / 'clean'
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([
                    str(root),
                    '--shingle', '2',
                    '--threshold', '0.8',
                    '--json', str(report),
                    '--write-dir', str(clean),
                ])
            self.assertEqual(code, 0)
            self.assertIn('Scanned 2 paragraphs', output.getvalue())
            payload = json.loads(report.read_text(encoding='utf-8'))
            self.assertEqual(payload['summary']['duplicates'], 1)
            self.assertTrue((clean / 'a.txt').exists())
            self.assertFalse((clean / 'b.txt').exists())

    def test_invalid_threshold_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'corpus'
            root.mkdir()
            (root / 'a.txt').write_text('hello world', encoding='utf-8')
            with self.assertRaises(SystemExit) as caught:
                main([str(root), '--threshold', '0'])
            self.assertEqual(caught.exception.code, 2)

    def test_quiet_suppresses_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'corpus'
            root.mkdir()
            (root / 'a.txt').write_text('quiet words here', encoding='utf-8')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(root), '--quiet'])
            self.assertEqual(code, 0)
            self.assertEqual(output.getvalue(), '')


if __name__ == '__main__':
    unittest.main()

"""Command line interface for corpusdedupe."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .dedupe import deduplicate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='corpusdedupe',
        description='Find near-duplicate paragraphs using shingle hashes.',
    )
    parser.add_argument('corpus', type=Path, help='file or directory to scan')
    parser.add_argument('--shingle', type=int, default=5, help='words per shingle (default: 5)')
    parser.add_argument('--threshold', type=float, default=0.9, help='Jaccard score needed (default: 0.9)')
    parser.add_argument('--json', dest='json_path', type=Path, help='write a JSON report')
    parser.add_argument('--write-dir', type=Path, help='write kept paragraphs to this directory')
    parser.add_argument('--quiet', action='store_true', help='skip the text summary')
    return parser


def validate_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.shingle < 1:
        parser.error('--shingle must be at least 1')
    if not 0.0 < args.threshold <= 1.0:
        parser.error('--threshold must be greater than 0 and at most 1')
    if not args.corpus.exists():
        parser.error(f'corpus path does not exist: {args.corpus}')


def write_kept(kept, corpus: Path, output_dir: Path) -> None:
    base = corpus if corpus.is_dir() else corpus.parent
    grouped: dict[str, list] = {}
    for paragraph in kept:
        grouped.setdefault(paragraph.path, []).append(paragraph)
    for source, paragraphs in grouped.items():
        source_path = Path(source)
        try:
            relative = source_path.relative_to(base)
        except ValueError:
            relative = Path(source_path.name)
        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            '\n\n'.join(paragraph.text for paragraph in paragraphs) + '\n',
            encoding='utf-8',
        )


def report_payload(args, kept, duplicates) -> dict:
    paths = {paragraph.path for paragraph in kept}
    paths.update(record.path for record in duplicates)
    paths.update(record.duplicate_of_path for record in duplicates)
    return {
        'corpus': str(args.corpus),
        'shingle': args.shingle,
        'threshold': args.threshold,
        'summary': {
            'files': len(paths),
            'scanned': len(kept) + len(duplicates),
            'kept': len(kept),
            'duplicates': len(duplicates),
        },
        'duplicates': [
            {
                'path': record.path,
                'paragraph': record.ordinal,
                'duplicate_of': record.duplicate_of_path,
                'duplicate_of_paragraph': record.duplicate_of_ordinal,
                'score': round(record.score, 4),
            }
            for record in duplicates
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_args(parser, args)
    kept, duplicates = deduplicate(args.corpus, args.shingle, args.threshold)
    payload = report_payload(args, kept, duplicates)
    if args.json_path is not None:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')
    if args.write_dir is not None:
        write_kept(kept, args.corpus, args.write_dir)
    if not args.quiet:
        scanned = payload['summary']['scanned']
        files = payload['summary']['files']
        kept_count = payload['summary']['kept']
        duplicate_count = payload['summary']['duplicates']
        print(f'Scanned {scanned} paragraphs across {files} files')
        print(f'Kept {kept_count}, removed {duplicate_count} near-duplicates')
        for record in duplicates:
            print(
                f'  {record.path} #{record.ordinal} -> '
                f'{record.duplicate_of_path} #{record.duplicate_of_ordinal} '
                f'({record.score:.2f})'
            )
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

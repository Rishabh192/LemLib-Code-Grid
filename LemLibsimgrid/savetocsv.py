#!/usr/bin/env python3
"""
save_actions_to_csv.py

Read LemLib code and expected code (from files or stdin), parse LemLib into individual actions
(using parse_lemlib from converter.py), and append each action as its own row to a CSV.

Usage examples:
  python save_actions_to_csv.py --lemlib path/to/lemlib.txt --expected path/to/expected.txt
  cat lemlib.txt | python save_actions_to_csv.py --expected expected.txt
  cat both.txt | python save_actions_to_csv.py   # where both.txt contains lemlib, then a line with exactly '---', then expected

CSV output columns:
  lemlib_code, expected_code,
  action_index, action_type,
  from_x, from_y, from_a,
  to_x, to_y, to_a,
  delta_angle, distance

Notes:
- Requires `converter.py` (parse_lemlib) present in same directory.
- Each action from parse_lemlib produces one row in the CSV. If no actions are found, no rows are written.
"""
from __future__ import annotations
import argparse
import sys
import csv
import json
from pathlib import Path

# import parser
try:
    from converter import parse_lemlib
except Exception as e:
    raise SystemExit(f"Failed to import parse_lemlib from converter.py: {e}")


def read_stdin_split() -> tuple[str, str]:
    text = sys.stdin.read()
    # accept both unix and windows separators
    if '\n---\n' in text:
        return text.split('\n---\n', 1)[0], text.split('\n---\n', 1)[1]
    if '\r\n---\r\n' in text:
        return text.split('\r\n---\r\n', 1)[0], text.split('\r\n---\r\n', 1)[1]
    raise SystemExit("When reading both inputs from stdin you must separate them with a line containing exactly '---'")


def append_actions_to_csv(lemlib_text: str, expected_text: str, out_path: Path) -> int:
    parsed = parse_lemlib(lemlib_text)
    actions = parsed.get('actions', [])
    if not actions:
        return 0

    header = [
        'lemlib_code', 'expected_code',
        'action_index', 'action_type',
        'from_x', 'from_y', 'from_a',
        'to_x', 'to_y', 'to_a',
        'delta_angle', 'distance'
    ]

    write_header = not out_path.exists()
    with out_path.open('a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=header, quoting=csv.QUOTE_MINIMAL)
        if write_header:
            writer.writeheader()
        for i, a in enumerate(actions, start=1):
            row = {
                'lemlib_code': lemlib_text,
                'expected_code': expected_text,
                'action_index': i,
                'action_type': a.get('type'),
                'from_x': a.get('from', {}).get('x'),
                'from_y': a.get('from', {}).get('y'),
                'from_a': a.get('from', {}).get('a'),
                'to_x': a.get('to', {}).get('x'),
                'to_y': a.get('to', {}).get('y'),
                'to_a': a.get('to', {}).get('a'),
                'delta_angle': a.get('deltaAngle'),
                'distance': a.get('distance')
            }
            writer.writerow(row)
    return len(actions)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description='Parse LemLib and append individual actions to CSV')
    p.add_argument('--lemlib', '-l', help='Path to LemLib file (omit to read from stdin)')
    p.add_argument('--expected', '-e', help='Path to expected code file (omit to read from stdin)')
    p.add_argument('--out', '-o', default='data.csv', help='Output CSV path (default: data.csv)')
    args = p.parse_args(argv)

    lemlib_text = None
    expected_text = None

    if args.lemlib and args.expected:
        lemlib_text = Path(args.lemlib).read_text(encoding='utf-8')
        expected_text = Path(args.expected).read_text(encoding='utf-8')
    elif args.lemlib and not args.expected:
        lemlib_text = Path(args.lemlib).read_text(encoding='utf-8')
        expected_text = sys.stdin.read()
    elif args.expected and not args.lemlib:
        expected_text = Path(args.expected).read_text(encoding='utf-8')
        lemlib_text = sys.stdin.read()
    else:
        lemlib_text, expected_text = read_stdin_split()

    if not lemlib_text.strip():
        raise SystemExit('Empty LemLib input')
    if not expected_text.strip():
        raise SystemExit('Empty expected code input')

    out_path = Path(args.out)
    count = append_actions_to_csv(lemlib_text, expected_text, out_path)
    if count:
        print(f'Appended {count} action rows to {out_path.resolve()}')
    else:
        print('No actions found; nothing was written to CSV')


if __name__ == '__main__':
    main()

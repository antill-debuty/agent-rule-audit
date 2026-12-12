#!/usr/bin/env python3
"""Read-only, local measurements and regression checks for agent workflows."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

VERSION = '0.2.0'
LIMIT = 10 * 1024 * 1024
MAX_TASKS = 1000
MAX_FILES = 100
MAX_RUNS = 100_000


def read_text(path):
    # Refuse FIFOs, devices and directories before opening; fstat again after open.
    if not stat.S_ISREG(Path(path).stat().st_mode):
        raise ValueError('Expected a regular file')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0))
    with os.fdopen(fd, 'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError('Expected a regular file')
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('File exceeds 10 MiB')
    return data, data.decode('utf-8-sig')


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate JSON key')
        out[key] = value
    return out


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_object)


def integer(value, maximum=MAX_RUNS):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError('Expected a bounded nonnegative integer')
    return value


def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def inspect(path, runs):
    integer(runs)
    raw, text = read_text(path)
    counts = collections.Counter(lines(text))
    return {'bytes': len(raw), 'characters': len(text), 'lines': len(text.splitlines()),
            'sha256': hashlib.sha256(raw).hexdigest(),
            'duplicate_nonempty_lines': sum(n - 1 for n in counts.values()),
            'estimated_full_read_bytes_per_day': len(raw) * runs}


def reduction(before, after):
    return round(100 * (1 - after / before), 2) if before else None


def compare(before, after, locks):
    raw_b, b = read_text(before)
    raw_a, a = read_text(after)
    _, lock_text = read_text(locks)
    clauses = lines(lock_text)
    if not clauses or len(set(clauses)) != len(clauses):
        raise ValueError('Lock file must have unique nonempty clauses')
    b_set, a_set = set(lines(b)), set(lines(a))
    missing_before = [i + 1 for i, x in enumerate(clauses) if x not in b_set]
    missing_after = [i + 1 for i, x in enumerate(clauses) if x not in a_set]
    return {'before_bytes': len(raw_b), 'after_bytes': len(raw_a),
            'before_characters': len(b), 'after_characters': len(a),
            'byte_reduction_percent': reduction(len(raw_b), len(raw_a)),
            'lock_count': len(clauses), 'missing_lock_numbers_before': missing_before,
            'missing_lock_numbers_after': missing_after,
            'exact_lock_check_pass': not (missing_before or missing_after),
            'warning': 'Exact whole-line retention does not establish semantic consistency or safety.'}


def load_budget(manifest, max_weekly_bytes=None):
    _, text = read_text(manifest)
    spec = parse_json(text)
    if not isinstance(spec, dict) or set(spec) != {'version', 'tasks'} or type(spec['version']) is not int or spec['version'] != 1:
        raise ValueError('Invalid budget schema')
    tasks = spec['tasks']
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= MAX_TASKS:
        raise ValueError('Invalid task count')
    root = Path(manifest).resolve().parent
    cache, rows = {}, []
    for idx, task in enumerate(tasks, 1):
        if not isinstance(task, dict) or set(task) != {'runs_per_week', 'files'}:
            raise ValueError('Invalid task schema')
        runs = integer(task['runs_per_week'])
        files = task['files']
        if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
            raise ValueError('Invalid file list')
        seen, total = set(), 0
        for name in files:
            if not isinstance(name, str) or not name or Path(name).is_absolute():
                raise ValueError('Expected a relative path')
            p = (root / name).resolve(strict=True)
            if not p.is_relative_to(root) or p in seen:
                raise ValueError('Path escapes manifest root or is duplicated')
            seen.add(p)
            if p not in cache:
                # Only keep lengths, not file contents.
                raw, _ = read_text(p)
                cache[p] = len(raw)
            total += cache[p]
        rows.append({'task_index': idx, 'runs_per_week': runs,
                     'full_read_bytes_per_run': total,
                     'estimated_full_read_bytes_per_week': total * runs})
    total = sum(r['estimated_full_read_bytes_per_week'] for r in rows)
    if max_weekly_bytes is not None:
        integer(max_weekly_bytes, 10**18)
    passed = max_weekly_bytes is None or total <= max_weekly_bytes
    return {'tasks': sorted(rows, key=lambda r: (-r['estimated_full_read_bytes_per_week'], r['task_index'])),
            'unique_files': len(cache), 'estimated_full_read_bytes_per_week': total,
            'max_weekly_bytes': max_weekly_bytes, 'budget_check_pass': passed,
            'note': 'Assumes every listed file is read in full every run. Not actual tokens, billing, or quota.'}


def state_rows(path):
    raw, text = read_text(path)
    rows = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        row = parse_json(line)
        if not isinstance(row, dict) or set(row) != {'id', 'status'}:
            raise ValueError('Expected exactly id and status')
        key, status = row['id'], row['status']
        if any(not isinstance(x, str) or not x or x != x.strip() for x in (key, status)):
            raise ValueError('Invalid id or status')
        if key in rows:
            raise ValueError('Duplicate id')
        rows[key] = status
    return raw, rows


def check_state(before, after, allow_empty_baseline=False):
    raw_b, b = state_rows(before)
    raw_a, a = state_rows(after)
    if not b and not allow_empty_baseline:
        raise ValueError('Empty baseline must be explicitly allowed')
    missing = len(b.keys() - a.keys())
    added = len(a.keys() - b.keys())
    changed = sum(b[k] != a[k] for k in b.keys() & a.keys())
    return {'before_records': len(b), 'after_records': len(a), 'missing_ids': missing,
            'unexpected_ids': added, 'changed_statuses': changed,
            'before_sha256': hashlib.sha256(raw_b).hexdigest(),
            'after_sha256': hashlib.sha256(raw_a).hexdigest(),
            'state_check_pass': not (missing or added or changed),
            'warning': 'Checks id/status projections only, not the completeness of the source log or preserved archive.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', action='version', version=VERSION)
    sub = parser.add_subparsers(dest='command', required=True)
    i = sub.add_parser('inspect'); i.add_argument('files', nargs='+'); i.add_argument('--runs-per-day', type=int, default=1)
    c = sub.add_parser('compare'); c.add_argument('before'); c.add_argument('after'); c.add_argument('--locks', required=True)
    b = sub.add_parser('budget'); b.add_argument('manifest'); b.add_argument('--max-weekly-bytes', type=int)
    s = sub.add_parser('state-check'); s.add_argument('before'); s.add_argument('after'); s.add_argument('--allow-empty-baseline', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.command == 'inspect':
            result = {'files': [{'index': n + 1, **inspect(p, args.runs_per_day)} for n, p in enumerate(args.files)],
                      'runs_per_day': args.runs_per_day, 'note': 'Full-read byte estimate, not actual model tokens or quota.'}
            code = 0
        elif args.command == 'compare':
            result = compare(args.before, args.after, args.locks)
            code = 0 if result['exact_lock_check_pass'] else 1
        elif args.command == 'budget':
            result = load_budget(args.manifest, args.max_weekly_bytes)
            code = 0 if result['budget_check_pass'] else 1
        else:
            result = check_state(args.before, args.after, args.allow_empty_baseline)
            code = 0 if result['state_check_pass'] else 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return code
    except (OSError, UnicodeError, ValueError, RecursionError, RuntimeError):
        print('Input could not be read or validated. Check UTF-8, schema, paths, permissions, and limits.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())

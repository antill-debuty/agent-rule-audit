"""Reproduce a fictional log-bloat case without using private logs or an API."""
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit import inspect, check_state, reduction

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    old, new = root / 'diary.jsonl', root / 'compact.jsonl'
    # Both files contain the same 100 unique records; the first additionally
    # carries a fictional diagnostic note in each row.
    state = [{'id': f'example-{i:03d}', 'status': 'pending' if i % 4 == 0 else 'notified'} for i in range(100)]
    def write(p, rows):
        p.write_text(''.join(json.dumps(x, separators=(',', ':'))+'\n' for x in rows), encoding='utf-8')
    write(old, [dict(x, note='Routine successful check. ' * 120) for x in state])
    write(new, state)
    baseline_projection = root / 'baseline-projection.jsonl'
    # Illustrative extraction only: real workflows must verify extraction
    # against their own original log and retain the raw archive.
    write(baseline_projection, [{k: x[k] for k in ('id','status')} for x in map(json.loads, old.read_text(encoding='utf-8').splitlines())])
    a, b = inspect(old, 8), inspect(new, 8)
    checked = check_state(baseline_projection, new)
    print(json.dumps({'synthetic_example': True, 'records': len(state),
        'before_bytes': a['bytes'], 'after_bytes': b['bytes'],
        'byte_reduction_percent': reduction(a['bytes'], b['bytes']),
        'hypothetical_daily_full_read_bytes_before': a['estimated_full_read_bytes_per_day'],
        'hypothetical_daily_full_read_bytes_after': b['estimated_full_read_bytes_per_day'],
        'id_status_projection_matches': checked['state_check_pass'],
        'not_provider_token_or_quota_measurement': True}, indent=2))

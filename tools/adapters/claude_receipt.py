#!/usr/bin/env python3
"""Convert Claude Code stream-json output into a Re.O execution.py receipt (stdlib only)."""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path


def _nonneg_num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        return None
    return value


def _sum_tokens(usage_obj):
    if not isinstance(usage_obj, dict):
        return None
    keys = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')
    present = [_nonneg_num(usage_obj.get(k)) for k in keys if usage_obj.get(k) is not None]
    if not present:
        return None
    total = sum(present)
    return int(total) if float(total).is_integer() else total


def parse_claude_stream(text):
    """Extract authoritative usage from Claude stream-json without substituting turns for llm_calls."""
    result_event = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get('type') == 'result':
            result_event = event

    if result_event is None:
        return {
            'status': 'failed',
            'usage': {'llm_calls': None, 'tokens': None, 'cost_usd': None},
        }

    is_error = bool(result_event.get('is_error')) or result_event.get('subtype') not in (None, 'success')
    tokens = _sum_tokens(result_event.get('usage'))
    if tokens is None and isinstance(result_event.get('modelUsage'), dict):
        per_model = [_sum_tokens(m) for m in result_event['modelUsage'].values()]
        if per_model and all(v is not None for v in per_model):
            tokens = sum(per_model)
    cost = _nonneg_num(result_event.get('total_cost_usd'))
    # Never substitute num_turns or tool counts for llm_calls.
    raw_calls = result_event.get('llm_calls')
    llm_calls = raw_calls if type(raw_calls) is int and raw_calls >= 0 else None

    return {
        'status': 'failed' if is_error else 'passed',
        'usage': {'llm_calls': llm_calls, 'tokens': tokens, 'cost_usd': cost},
    }


def _read_stdin_payload():
    if sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    return json.loads(raw) if raw else {}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-stream', help='read Claude stream-json from file instead of executing a command')
    parser.add_argument('--review-actor', help='optional host-observed independent reviewer ID')
    parser.add_argument('--review-decision', choices=['passed', 'failed'])
    parser.add_argument('--reviewed-json', help='optional explicit mapping of reviewed artifact -> sha256')
    parser.add_argument('--timeout', type=float, help='optional command timeout seconds')
    parser.add_argument('cmd', nargs=argparse.REMAINDER, help='command to run after --')
    args = parser.parse_args(argv)

    try:
        payload = _read_stdin_payload()
        if args.from_stream:
            stream_text = Path(args.from_stream).read_text(encoding='utf-8')
            receipt = parse_claude_stream(stream_text)
        else:
            cmd = list(args.cmd)
            if cmd and cmd[0] == '--':
                cmd = cmd[1:]
            if not cmd:
                raise ValueError('provide --from-stream <file> or -- <command...>')
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
            receipt = parse_claude_stream(proc.stdout)
            if proc.returncode != 0:
                receipt['status'] = 'failed'

        if args.review_actor:
            if not args.review_decision:
                raise ValueError('--review-decision is required with --review-actor')
            reviewed = (
                json.loads(Path(args.reviewed_json).read_text(encoding='utf-8'))
                if args.reviewed_json
                else dict(payload.get('dependency_outputs', {}))
            )
            receipt['review'] = {
                'actor': args.review_actor,
                'decision': args.review_decision,
                'reviewed': reviewed,
            }

        print(json.dumps(receipt, ensure_ascii=False, allow_nan=False))
        return 0
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'status': 'failed', 'error': str(exc),
                          'usage': {'llm_calls': None, 'tokens': None, 'cost_usd': None}}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

#!/usr/bin/env python3
"""Convert Codex --json JSONL output into a Re.O execution.py receipt (stdlib only)."""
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


def parse_codex_jsonl(text):
    """Extract observed token/cost usage from Codex JSONL; missing fields stay null."""
    tokens_total = 0
    saw_tokens = False
    cost_total = 0.0
    saw_cost = False
    saw_turn_completed = False
    saw_failure = False

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        etype = event.get('type', '')
        if etype in ('error', 'turn.failed'):
            saw_failure = True
        if etype == 'turn.completed':
            saw_turn_completed = True
        usage = event.get('usage')
        if isinstance(usage, dict):
            parts = [_nonneg_num(usage.get(k)) for k in ('input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens')]
            present = [v for v in parts if v is not None]
            if present:
                saw_tokens = True
                tokens_total += sum(present)
            cost = _nonneg_num(usage.get('cost_usd'))
            if cost is not None:
                saw_cost = True
                cost_total += cost
        top_cost = _nonneg_num(event.get('cost_usd'))
        if top_cost is not None:
            saw_cost = True
            cost_total += top_cost

    if not saw_turn_completed and not saw_failure:
        status = 'failed'
    else:
        status = 'failed' if saw_failure else 'passed'

    tokens = (int(tokens_total) if float(tokens_total).is_integer() else tokens_total) if saw_tokens else None
    cost = cost_total if saw_cost else None
    # Never substitute turn count for llm_calls.
    return {
        'status': status,
        'usage': {'llm_calls': None, 'tokens': tokens, 'cost_usd': cost},
    }


def _read_stdin_payload():
    if sys.stdin.isatty():
        return {}
    raw = sys.stdin.read().strip()
    return json.loads(raw) if raw else {}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-jsonl', help='read Codex JSONL output from file instead of executing a command')
    parser.add_argument('--review-actor', help='optional host-observed independent reviewer ID')
    parser.add_argument('--review-decision', choices=['passed', 'failed'])
    parser.add_argument('--reviewed-json', help='optional explicit mapping of reviewed artifact -> sha256')
    parser.add_argument('--timeout', type=float, help='optional command timeout seconds')
    parser.add_argument('cmd', nargs=argparse.REMAINDER, help='command to run after --')
    args = parser.parse_args(argv)

    try:
        payload = _read_stdin_payload()
        if args.from_jsonl:
            raw_text = Path(args.from_jsonl).read_text(encoding='utf-8')
            receipt = parse_codex_jsonl(raw_text)
        else:
            cmd = list(args.cmd)
            if cmd and cmd[0] == '--':
                cmd = cmd[1:]
            if not cmd:
                raise ValueError('provide --from-jsonl <file> or -- <command...>')
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
            receipt = parse_codex_jsonl(proc.stdout)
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

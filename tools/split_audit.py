#!/usr/bin/env python3
"""Check saved train/test splits. Does not select splits or certify absence of all leakage."""
from _validation import Parser, emit, envelope, finite, load_inputs, partitions, protect_outputs


def audit(rows, assignments, provenance):
    findings, counts = [], {}
    group, features, time = (provenance[k] for k in ('group_column', 'feature_columns', 'time_column'))
    for fold, parts in partitions(rows, assignments, provenance).items():
        train, test = parts['train'], parts['test']
        counts[fold] = {'train': len(train), 'test': len(test)}
        if group:
            overlap = sorted({r[group] for r in train} & {r[group] for r in test})
            if overlap:
                findings.append({'fold': fold, 'kind': 'group_overlap', 'groups': overlap})
        train_vectors = {tuple(finite(r[c]) for c in features) for r in train}
        overlap_ids = [r[provenance['id_column']] for r in test
                       if tuple(finite(r[c]) for c in features) in train_vectors]
        if overlap_ids:
            findings.append({'fold': fold, 'kind': 'feature_overlap', 'sample_ids': overlap_ids})
        if time and max(finite(r[time]) for r in train) >= min(finite(r[time]) for r in test):
            findings.append({'fold': fold, 'kind': 'time_overlap'})
    warnings = [f'{f["fold"]}: {f["kind"]} requires investigation' for f in findings]
    return envelope('split_audit', {'folds': counts, 'findings': findings}, provenance, warnings)


def main(argv=None):
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('data')
        parser.add_argument('--splits', required=True)
        parser.add_argument('--id', required=True)
        parser.add_argument('--features', nargs='+', required=True)
        parser.add_argument('--group')
        parser.add_argument('--time', help='numeric ordered time column; equal times across partitions are flagged')
        parser.add_argument('--output')
        parser.add_argument('--compact', action='store_true', help='emit compact single-line JSON')
        args = parser.parse_args(argv)
        protect_outputs([args.output], [args.data, args.splits])
        report = audit(*load_inputs(args.data, args.splits, args.id, args.features, args.group, args.time))
        return emit(report, args.output, compact=args.compact)
    except (OSError, ValueError, TypeError) as error:
        return emit(envelope('split_audit', errors=[str(error)]))


if __name__ == '__main__':
    raise SystemExit(main())

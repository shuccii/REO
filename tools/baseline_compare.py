#!/usr/bin/env python3
"""Evaluate fixed regression baselines on audited splits; save held-out predictions."""
import csv
import math
from pathlib import Path
from _validation import (Parser, digest, emit, envelope, finite, numeric_matrix, partitions,
                         protect_outputs, read_csv, require_audit, standardize)


def candidate_values(path, expected):
    if not path:
        return {}
    values = {}
    for row in read_csv(path, ['sample_id', 'fold', 'prediction']):
        key = row['sample_id'], row['fold']
        if key in values:
            raise ValueError('duplicate candidate sample/fold key')
        values[key] = finite(row['prediction'])
    if set(values) != expected:
        raise ValueError('candidate predictions must match all and only held-out sample/fold keys')
    return values


def evaluate(rows, assignments, provenance, target, candidate=None):
    import numpy as np
    if target in {provenance['id_column'], provenance['group_column'], provenance['time_column'],
                  *provenance['feature_columns']}:
        raise ValueError('target must not be an ID/group/time/feature column')
    if target not in rows[0]:
        raise ValueError(f'missing target column: {target}')
    for row in rows:
        finite(row[target])
    folds = partitions(rows, assignments, provenance)
    expected = {(r[provenance['id_column']], fold) for fold, p in folds.items() for r in p['test']}
    candidates = candidate_values(candidate, expected)
    predictions, results = [], {}
    for fold, parts in folds.items():
        train, test = parts['train'], parts['test']
        if len(train) < 3:
            raise ValueError('fixed kNN(k=3) requires at least three training rows per fold')
        x, xt = standardize(numeric_matrix(train, provenance['feature_columns']),
                             numeric_matrix(test, provenance['feature_columns']))
        y = numeric_matrix(train, [target]).ravel()
        yt = numeric_matrix(test, [target]).ravel()
        center = float(y.mean())
        # Ridge objective: squared error sum + alpha * squared coefficient norm, alpha=1.
        coef = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ (y - center))
        squared = ((xt[:, None, :] - x[None, :, :]) ** 2).sum(axis=2)
        nearest = np.argsort(squared, axis=1, kind='stable')[:, :3]
        output = {'pred_mean': np.full(len(test), center), 'pred_ridge': center + xt @ coef,
                  'pred_knn': y[nearest].mean(axis=1)}
        if candidate:
            output['pred_candidate'] = np.asarray([candidates[(r[provenance['id_column']], fold)] for r in test])
        metrics = {}
        for name, values in output.items():
            errors = values - yt
            mae, rmse = float(np.abs(errors).mean()), float(np.sqrt(np.mean(errors ** 2)))
            if not np.isfinite(values).all() or not math.isfinite(mae) or not math.isfinite(rmse):
                raise ValueError('nonfinite model result; rescale inputs before evaluation')
            metrics[name] = {'mae': mae, 'rmse': rmse}
        results[fold] = {'n_train': len(train), 'n_test': len(test), 'metrics': metrics}
        for i, row in enumerate(test):
            predictions.append({'sample_id': row[provenance['id_column']],
                                'group': row[provenance['group_column']] if provenance['group_column'] else row[provenance['id_column']],
                                'fold': fold, 'y': float(yt[i]), **{name: float(values[i]) for name, values in output.items()}})
    return predictions, results


def main(argv=None):
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('data')
        parser.add_argument('--splits', required=True)
        parser.add_argument('--audit', required=True)
        parser.add_argument('--target', required=True)
        parser.add_argument('--candidate', help='CSV: sample_id,fold,prediction; held-out predictions only')
        parser.add_argument('--predictions', required=True, help='destination CSV compatible with compare_models.py')
        parser.add_argument('--output', help='optional JSON report destination')
        parser.add_argument('--compact', action='store_true', help='emit compact single-line JSON')
        args = parser.parse_args(argv)
        protect_outputs([args.predictions, args.output], [args.data, args.splits, args.audit, args.candidate])
        rows, assignments, provenance = require_audit(args.data, args.splits, args.audit)
        import numpy as np
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            predictions, folds = evaluate(rows, assignments, provenance, args.target, args.candidate)
        provenance = {**provenance, 'target': args.target, 'audit_sha256': digest(args.audit),
                      'parameters': {'ridge_alpha': 1.0, 'knn_k': 3, 'scaling': 'train mean/std, constant scale=1'},
                      'numpy_version': np.__version__}
        if args.candidate:
            provenance['candidate_sha256'] = digest(args.candidate)
        report = envelope('baseline_compare', {'folds': folds, 'predictions_file': str(args.predictions)}, provenance)
        # Validate report before producing artifacts.
        import json
        json.dumps(report, allow_nan=False)
        with Path(args.predictions).open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(predictions[0]))
            writer.writeheader()
            writer.writerows(predictions)
        return emit(report, args.output, compact=args.compact)
    except (OSError, ValueError, TypeError, ImportError, ArithmeticError) as error:
        return emit(envelope('baseline_compare', errors=[str(error)]))


if __name__ == '__main__':
    raise SystemExit(main())

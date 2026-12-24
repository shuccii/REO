#!/usr/bin/env python3
"""Flag test points outside the training applicability domain on audited splits."""
import math
from _validation import (Parser, digest, emit, envelope, numeric_matrix, partitions,
                         protect_outputs, require_audit, standardize)


def assess_domain(rows, assignments, provenance, k=3, quantile=0.95):
    import numpy as np
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError('k must be a positive integer')
    if (isinstance(quantile, bool) or not isinstance(quantile, (int, float))
            or not math.isfinite(quantile) or not (0 < quantile <= 1)):
        raise ValueError('quantile must be in (0, 1]')

    features = provenance['feature_columns']
    id_col = provenance['id_column']
    group_col = provenance['group_column']
    folds_out = {}
    samples_out = []
    warnings = []

    for fold, parts in partitions(rows, assignments, provenance).items():
        train, test = parts['train'], parts['test']
        raw_train = numeric_matrix(train, features)
        raw_test = numeric_matrix(test, features)
        x_train, x_test = standardize(raw_train, raw_test)

        # Calibration excludes rows sharing the same independent unit (group or self).
        units = [r[group_col] if group_col else r[id_col] for r in train]
        unique_units = sorted(set(units))
        if len(unique_units) < 2:
            raise ValueError(f'{fold}: insufficient calibration units')

        dist_tt = np.sqrt(((x_train[:, None, :] - x_train[None, :, :]) ** 2).sum(axis=2))
        row_knn = {}
        for i, unit in enumerate(units):
            other_dists = sorted(float(dist_tt[i, j]) for j, other in enumerate(units) if other != unit)
            if len(other_dists) < k:
                raise ValueError(f'{fold}: insufficient calibration units for k={k}')
            row_knn[i] = other_dists[k - 1]

        unit_scores = []
        for unit in unique_units:
            unit_scores.append(max(row_knn[i] for i, u in enumerate(units) if u == unit))
        threshold = float(np.quantile(unit_scores, quantile))
        folds_out[fold] = {
            'n_train': len(train),
            'n_test': len(test),
            'n_calibration_units': len(unique_units),
            'threshold': threshold,
        }

        train_min = raw_train.min(axis=0)
        train_max = raw_train.max(axis=0)
        dist_te = np.sqrt(((x_test[:, None, :] - x_train[None, :, :]) ** 2).sum(axis=2))
        if dist_te.shape[1] < k:
            raise ValueError(f'{fold}: insufficient training rows for k={k}')
        for i, row in enumerate(test):
            knn_distance = float(np.sort(dist_te[i])[k - 1])
            beyond = bool(knn_distance > threshold)
            outside = [
                col for j, col in enumerate(features)
                if raw_test[i, j] < train_min[j] or raw_test[i, j] > train_max[j]
            ]
            samples_out.append({
                'sample_id': row[id_col],
                'fold': fold,
                'knn_distance': knn_distance,
                'beyond_distance_threshold': beyond,
                'outside_features': outside,
            })
            if beyond or outside:
                warnings.append(f'{fold}:{row[id_col]} outside training domain')

    return {'folds': folds_out, 'samples': samples_out}, warnings


def main(argv=None):
    try:
        parser = Parser(description=__doc__)
        parser.add_argument('data')
        parser.add_argument('--splits', required=True)
        parser.add_argument('--audit', required=True)
        parser.add_argument('--k', type=int, default=3)
        parser.add_argument('--quantile', type=float, default=0.95)
        parser.add_argument('--output')
        parser.add_argument('--compact', action='store_true', help='emit compact single-line JSON')
        args = parser.parse_args(argv)
        protect_outputs([args.output], [args.data, args.splits, args.audit])
        rows, assignments, provenance = require_audit(args.data, args.splits, args.audit)
        import numpy as np
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            results, warnings = assess_domain(rows, assignments, provenance, k=args.k, quantile=args.quantile)
        provenance = {
            **provenance,
            'audit_sha256': digest(args.audit),
            'parameters': {'k': args.k, 'quantile': args.quantile, 'scaling': 'train mean/std, constant scale=1'},
            'numpy_version': np.__version__,
        }
        return emit(envelope('domain_check', results, provenance, warnings), args.output, compact=args.compact)
    except (OSError, ValueError, TypeError, ImportError, ArithmeticError) as error:
        return emit(envelope('domain_check', errors=[str(error)]))


if __name__ == '__main__':
    raise SystemExit(main())

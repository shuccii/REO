"""Shared contracts for the new saved-split tools (legacy tools are unchanged)."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def config_digest(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError('numeric inputs must be finite')
    return number


def read_csv(path, required):
    with Path(path).open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not fields:
            raise ValueError('CSV headers must be nonempty and unique')
        if not set(required) <= set(fields):
            raise ValueError(f'missing columns: {sorted(set(required) - set(fields))}')
        rows = list(reader)
    if not rows:
        raise ValueError('CSV must contain rows')
    for row in rows:
        if None in row or any(v is None for v in row.values()):
            raise ValueError('CSV row width differs from header')
        for column in required:
            if not row[column].strip():
                raise ValueError(f'blank value in {column}')
    return rows


def load_inputs(data, splits, id_column, features, group_column=None, time_column=None):
    if not features or len(features) != len(set(features)):
        raise ValueError('feature columns must be nonempty and unique')
    if set(features) & {id_column, group_column, time_column}:
        raise ValueError('ID/group/time metadata cannot be model features')
    config = {'id_column': id_column, 'feature_columns': list(features),
              'group_column': group_column, 'time_column': time_column}
    rows = read_csv(data, [id_column, *features, *([group_column] if group_column else []),
                           *([time_column] if time_column else [])])
    ids = [r[id_column] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError('dataset sample IDs must be unique; use group for repeated independent units')
    for row in rows:
        for column in [*features, *([time_column] if time_column else [])]:
            finite(row[column])
    assignments = read_csv(splits, ['sample_id', 'fold', 'partition'])
    folds = {}
    for item in assignments:
        if item['partition'] not in ('train', 'test'):
            raise ValueError('partition must be train or test')
        fold = folds.setdefault(item['fold'], {})
        if item['sample_id'] in fold:
            raise ValueError('sample assigned more than once in a fold')
        fold[item['sample_id']] = item['partition']
    for fold in folds.values():
        if set(fold) != set(ids):
            raise ValueError('each fold must assign every dataset sample exactly once')
        if set(fold.values()) != {'train', 'test'}:
            raise ValueError('each fold needs both train and test samples')
    provenance = {**config, 'config_sha256': config_digest(config),
                  'data_sha256': digest(data), 'split_sha256': digest(splits)}
    return rows, assignments, provenance


def partitions(rows, assignments, provenance):
    by_id = {r[provenance['id_column']]: r for r in rows}
    folds = {}
    for item in assignments:
        folds.setdefault(item['fold'], {'train': [], 'test': []})[item['partition']].append(by_id[item['sample_id']])
    return folds


def envelope(tool, results=None, provenance=None, warnings=None, errors=None):
    warnings, errors = warnings or [], errors or []
    return {'schema_version': 1, 'tool': tool, 'status': 'error' if errors else 'warning' if warnings else 'ok',
            'provenance': provenance or {}, 'results': results or {}, 'warnings': warnings, 'errors': errors}


def emit(report, output=None, compact=False):
    fmt = {'separators': (',', ':')} if compact else {'indent': 2}
    text = json.dumps(report, ensure_ascii=False, allow_nan=False, **fmt)
    if output:
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(text)
    return {'ok': 0, 'warning': 1, 'error': 2}[report['status']]


def protect_outputs(outputs, inputs):
    out = [Path(p).resolve() for p in outputs if p]
    if len(out) != len(set(out)) or set(out) & {Path(p).resolve() for p in inputs if p}:
        raise ValueError('output files must be distinct and must not overwrite inputs')


def require_audit(data, splits, audit_path):
    from split_audit import audit
    saved = json.loads(Path(audit_path).read_text(encoding='utf-8'))
    if saved.get('schema_version') != 1 or saved.get('tool') != 'split_audit' or saved.get('status') != 'ok':
        raise ValueError('a successful split_audit report is required')
    p = saved.get('provenance', {})
    try:
        rows, assignments, provenance = load_inputs(data, splits, p['id_column'], p['feature_columns'],
                                                     p['group_column'], p['time_column'])
    except (KeyError, TypeError) as error:
        raise ValueError('invalid audit provenance') from error
    current = audit(rows, assignments, provenance)
    if current != saved:
        raise ValueError('audit is stale or modified; re-run split_audit on these inputs')
    return rows, assignments, provenance


def numeric_matrix(rows, columns):
    import numpy as np
    return np.asarray([[finite(r[c]) for c in columns] for r in rows], dtype=float)


def standardize(train, test):
    """Fit location/scale on training rows only; preserve constant-column shifts."""
    import numpy as np
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        center, scale = train.mean(axis=0), train.std(axis=0)
        scale = np.where(scale == 0, 1.0, scale)
        return (train - center) / scale, (test - center) / scale

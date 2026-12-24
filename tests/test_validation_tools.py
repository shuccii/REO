"""Behavioral tests for saved-split validation tools; all fixtures are synthetic."""
import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))


def call(main, args):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        code = main(list(map(str, args)))
    return code, json.loads(output.getvalue())


class ValidationFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / 'data.csv'
        self.splits = self.root / 'splits.csv'
        self.audit_path = self.root / 'audit.json'
        self.rows = [{'id': f's{i}', 'group': f'g{i}', 'time': str(i),
                      'x': str(i), 'y': str(2 * i + 1)} for i in range(7)]
        self.assignments = [{'sample_id': f's{i}', 'fold': 'f0',
                             'partition': 'train' if i < 6 else 'test'} for i in range(7)]
        self.save()

    def write(self, path, rows):
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def save(self):
        self.write(self.data, self.rows)
        self.write(self.splits, self.assignments)

    def audit(self, *extra):
        from split_audit import main
        return call(main, [self.data, '--splits', self.splits, '--id', 'id',
                           '--features', 'x', '--group', 'group', '--output', self.audit_path, *extra])


class SplitAuditTests(ValidationFixture):
    def test_valid_split_envelope_and_hashes(self):
        code, report = self.audit('--time', 'time')
        self.assertEqual((code, report['status'], report['tool']), (0, 'ok', 'split_audit'))
        self.assertEqual(report['schema_version'], 1)
        self.assertEqual(report['provenance']['data_sha256'], hashlib.sha256(self.data.read_bytes()).hexdigest())
        self.assertEqual(report['results']['folds']['f0'], {'train': 6, 'test': 1})
        self.assertEqual(json.loads(self.audit_path.read_text()), report)

    def test_group_overlap_and_feature_duplicates_are_reported(self):
        for change, finding in (({'group': 'g0'}, 'group_overlap'), ({'x': '0.0'}, 'feature_overlap')):
            with self.subTest(change=change):
                self.rows[-1].update(change)
                self.save()
                code, report = self.audit()
                self.assertEqual((code, report['status']), (1, 'warning'))
                self.assertIn(finding, [f['kind'] for f in report['results']['findings']])
                self.rows[-1].update({'group': 'g6', 'x': '6'})

    def test_future_training_is_reported(self):
        self.rows[-1]['time'] = '-1'
        self.save()
        code, report = self.audit('--time', 'time')
        self.assertEqual(code, 1)
        self.assertIn('time_overlap', [f['kind'] for f in report['results']['findings']])

    def test_invalid_assignments_and_nonfinite_features_fail(self):
        for change in ('missing', 'duplicate', 'unknown', 'nan', 'blank_group'):
            with self.subTest(change=change):
                self.setUp_inputs_for_invalid_case(change)
                code, report = self.audit()
                self.assertEqual((code, report['status']), (2, 'error'))
                self.assertTrue(report['errors'])

    def setUp_inputs_for_invalid_case(self, change):
        self.rows = [{'id': f's{i}', 'group': f'g{i}', 'time': str(i), 'x': str(i), 'y': str(i)} for i in range(7)]
        self.assignments = [{'sample_id': f's{i}', 'fold': 'f0', 'partition': 'train' if i < 6 else 'test'} for i in range(7)]
        if change == 'missing': self.assignments.pop()
        if change == 'duplicate': self.assignments.append(dict(self.assignments[0]))
        if change == 'unknown': self.assignments[-1]['sample_id'] = 'other'
        if change == 'nan': self.rows[0]['x'] = 'nan'
        if change == 'blank_group': self.rows[0]['group'] = ''
        self.save()

    def test_duplicate_dataset_ids_fail(self):
        self.rows[-1]['id'] = 's0'
        self.save()
        self.assertEqual(self.audit()[0], 2)

    def test_gate_rejects_changed_inputs_failed_and_tampered_audits(self):
        from _validation import require_audit
        self.audit()
        self.rows[0]['y'] = '999'
        self.save()
        with self.assertRaises(ValueError):
            require_audit(self.data, self.splits, self.audit_path)
        self.audit()
        report = json.loads(self.audit_path.read_text())
        report['provenance']['feature_columns'] = ['y']
        self.audit_path.write_text(json.dumps(report))
        with self.assertRaises(ValueError):
            require_audit(self.data, self.splits, self.audit_path)
        self.rows[-1]['group'] = 'g0'
        self.save()
        self.audit()
        with self.assertRaises(ValueError):
            require_audit(self.data, self.splits, self.audit_path)


class BaselineTests(ValidationFixture):
    def baseline(self, *extra):
        from baseline_compare import main
        return call(main, [self.data, '--splits', self.splits, '--audit', self.audit_path,
                           '--target', 'y', '--predictions', self.root / 'pred.csv', *extra])

    def test_training_only_predictions_match_hand_values(self):
        self.audit()
        code, report = self.baseline()
        self.assertEqual((code, report['status']), (0, 'ok'))
        with (self.root / 'pred.csv').open() as stream:
            predictions = list(csv.DictReader(stream))
        self.assertEqual(len(predictions), 1)
        self.assertEqual(predictions[0]['sample_id'], 's6')
        self.assertEqual(float(predictions[0]['pred_mean']), 6.0)
        self.assertAlmostEqual(float(predictions[0]['pred_ridge']), 12.0)
        self.assertEqual(float(predictions[0]['pred_knn']), 9.0)
        self.assertEqual(report['results']['folds']['f0']['metrics']['pred_mean']['mae'], 7.0)
        self.rows[-1]['y'] = '900'
        self.save()
        self.audit()
        self.baseline()
        with (self.root / 'pred.csv').open() as stream:
            changed = list(csv.DictReader(stream))[0]
        for column in ('pred_mean', 'pred_ridge', 'pred_knn'):
            self.assertEqual(changed[column], predictions[0][column])

    def test_stale_audit_and_target_as_feature_are_rejected(self):
        self.audit()
        self.rows[0]['x'] = '0.5'
        self.save()
        self.assertEqual(self.baseline()[0], 2)
        self.audit()
        self.assertEqual(self.baseline('--target', 'x')[0], 2)

    def test_candidate_join_and_invalid_keys(self):
        self.audit()
        candidate = self.root / 'candidate.csv'
        self.write(candidate, [{'sample_id': 's6', 'fold': 'f0', 'prediction': '12.5'}])
        code, report = self.baseline('--candidate', candidate)
        self.assertEqual(code, 0)
        self.assertEqual(report['results']['folds']['f0']['metrics']['pred_candidate']['mae'], 0.5)
        for change in ('wrong_key', 'duplicate', 'nan', 'extra'):
            with self.subTest(change=change):
                rows = [{'sample_id': 's6', 'fold': 'f0', 'prediction': '12.5'}]
                if change == 'wrong_key': rows[0]['fold'] = 'other'
                if change == 'duplicate': rows.append(dict(rows[0]))
                if change == 'nan': rows[0]['prediction'] = 'inf'
                if change == 'extra': rows.append({'sample_id': 's0', 'fold': 'f0', 'prediction': '1'})
                self.write(candidate, rows)
                self.assertEqual(self.baseline('--candidate', candidate)[0], 2)

    def test_output_cannot_overwrite_input(self):
        self.audit()
        original = self.data.read_bytes()
        self.assertEqual(self.baseline('--predictions', self.data)[0], 2)
        self.assertEqual(self.data.read_bytes(), original)


class DomainTests(ValidationFixture):
    def domain(self, *extra):
        from domain_check import main
        return call(main, [self.data, '--splits', self.splits, '--audit', self.audit_path, *extra])

    def test_far_point_and_train_only_threshold(self):
        self.audit()
        _, first = self.domain()
        self.rows[-1]['x'] = '100'
        self.save()
        self.audit()
        code, report = self.domain()
        self.assertEqual((code, report['status']), (1, 'warning'))
        fold = report['results']['folds']['f0']
        self.assertAlmostEqual(fold['threshold'], 3 / (35 / 12) ** 0.5)
        self.assertEqual(fold['threshold'], first['results']['folds']['f0']['threshold'])
        point = report['results']['samples'][0]
        self.assertAlmostEqual(point['knn_distance'], 97 / (35 / 12) ** 0.5)
        self.assertTrue(point['beyond_distance_threshold'])
        self.assertEqual(point['outside_features'], ['x'])

    def test_constant_feature_shift_is_reported(self):
        for i, row in enumerate(self.rows): row['constant'] = '1' if i == 6 else '0'
        self.save()
        self.audit('--features', 'x', 'constant')
        code, report = self.domain()
        self.assertEqual(code, 1)
        self.assertIn('constant', report['results']['samples'][0]['outside_features'])

    def test_calibration_excludes_same_group(self):
        for i, row in enumerate(self.rows): row['group'] = f'g{i // 2}'
        self.save()
        self.audit()
        _, report = self.domain()
        fold = report['results']['folds']['f0']
        self.assertEqual(fold['n_calibration_units'], 3)
        # End groups' largest third-neighbor distance is four x units; middle is three.
        self.assertAlmostEqual(fold['threshold'], 4 / (35 / 12) ** 0.5)

    def test_insufficient_calibration_units_and_invalid_parameters_fail(self):
        self.rows = self.rows[:4]
        self.assignments = self.assignments[:4]
        self.assignments[-1]['partition'] = 'test'
        self.save()
        self.audit()
        for args in ((), ('--k', '0'), ('--quantile', '1.1')):
            with self.subTest(args=args):
                code, report = self.domain(*args)
                self.assertEqual(code, 2)
                self.assertTrue(report['errors'])

    def test_stale_split_is_rejected(self):
        self.audit()
        self.assignments[0]['partition'] = 'test'
        self.save()
        self.assertEqual(self.domain()[0], 2)

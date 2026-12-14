import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


RUNNER = Path(__file__).resolve().parents[1] / 'evals' / 'bench' / 'run.py'


class BenchmarkPreflightTests(unittest.TestCase):
    def cli(self, tasks='paper_mat', arms='base,reo', *options):
        with tempfile.TemporaryDirectory() as tmp:
            # Make provider launch fail even if Claude is installed on the host.
            env = dict(os.environ, PATH=tmp, BENCH_CURRENT_PLUGIN='')
            return subprocess.run(
                [sys.executable, str(RUNNER), tasks, '2', '1', arms,
                 '--model', 'fixed-model', *options],
                text=True, capture_output=True, env=env,
            )

    def test_dry_run_rotates_arm_order_without_launching_provider(self):
        result = self.cli('paper_mat', 'base,reo', '--dry-run', '--max-runs', '4')
        self.assertEqual(result.returncode, 0, result.stderr)
        plan = json.loads(result.stdout)
        self.assertEqual([(j['arm'], j['rep']) for j in plan['jobs']],
                         [('base', 1), ('reo', 1), ('reo', 2), ('base', 2)])

    def test_invalid_matrix_is_rejected_before_provider_launch(self):
        for tasks, arms, limit, message in [
            ('paper_mat,typo', 'base,reo', '10', 'Unknown task'),
            ('paper_mat', 'base,base', '10', 'Duplicate'),
            ('paper_mat', 'base,current', '10', 'BENCH_CURRENT_PLUGIN'),
            ('paper_mat', 'base,reo', '3', 'max-runs'),
        ]:
            with self.subTest(tasks=tasks, arms=arms, limit=limit):
                result = self.cli(tasks, arms, '--max-runs', limit)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(message, result.stderr)
                self.assertNotIn('Traceback', result.stderr)

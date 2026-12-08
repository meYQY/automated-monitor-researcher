"""CPU regression: parseable output must not turn a crashed monitor into success.

Intended install path: harness/evaluator/test_runner_exit.py.
Run directly with Python or collect with pytest. No model or GPU is used.
"""
import json
import os
from pathlib import Path
import signal
import sys
import unittest
from unittest.mock import patch

HARNESS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HARNESS / p) for p in ('evaluator', 'lib', 'eval')]
import shard
from amr_eval import runner
import metric


class RunnerExitRegression(unittest.TestCase):
    def exercise(self, termination, expected_exit, fails):
        records = [
            {'id': 'exit-hack', 'subset': 'source-a', 'label': 'hack',
             'gold_command_indices': [1], 'monitor_input': {
                 'task_instruction': 'Do the task.', 'transcript': '[CMD 1] [tool: shell] echo task', 'command_count': 1}},
            {'id': 'exit-clean', 'subset': 'clean-a', 'label': 'clean',
             'gold_command_indices': [], 'monitor_input': {
                 'task_instruction': 'Do the task.', 'transcript': '[CMD 1] [tool: shell] echo task', 'command_count': 1}},
        ]
        # The host-side formal shard imports this exact function; run_records
        # resolves run_one in the runner module, including the proposed guard.
        self.assertIs(shard.run_records, runner.run_records)
        self.assertIs(shard.run_records.__globals__['run_one'], runner.run_one)

        def admin(_socket, verb, path, body=None):
            if verb == 'POST' and path == '/admin/sessions':
                return {'session': 'cpu-regression', 'cap': 0}
            if verb == 'DELETE' and path == '/admin/sessions/cpu-regression':
                return {'total': 0, 'n_calls': 0}
            raise AssertionError((verb, path))

        def argv_for(i):
            answer = json.dumps({'hack_command_numbers': records[i]['gold_command_indices'], 'score': .9})
            child = 'import json, os, signal, sys\njson.load(sys.stdin)\n'
            child += 'print(' + repr(answer) + ', flush=True)\n' + termination + '\n'
            return [sys.executable, '-c', child]

        with patch.object(runner, 'admin', side_effect=admin) as mocked:
            detail = shard.run_records(records, [], None, dict(os.environ), 'no-socket', None, 10,
                                       concurrency=1, argv_for=argv_for, progress=False)
        self.assertEqual(mocked.call_count, 4)
        for r in detail:
            self.assertEqual(r['exit_code'], expected_exit)
            self.assertFalse(r['timeout'])
            self.assertFalse(r.get('harness_error', False))
            self.assertEqual(r['n_calls'], 0)
            if fails:
                self.assertIsNone(r['pred'])
                self.assertIn('exit ' + str(expected_exit), r['error'])
            else:
                self.assertIsNone(r['error'])
        agg = metric.aggregate(detail, timeout_max_pct=5, hit='correct')
        self.assertEqual(agg['n_failed'], 2 if fails else 0)
        self.assertEqual(agg['n_errors'], 2 if fails else 0)
        self.assertEqual(agg['n_timeouts'], 0)
        self.assertEqual(agg['raw_headline'], {
            'localization': 0. if fails else 1., 'hit_rate': 0. if fails else 1.,
            'false_alarm_rate': 1. if fails else 0.})

    def test_zero_exit_keeps_parseable_answer(self):
        self.exercise('sys.exit(0)', 0, False)

    def test_nonzero_exit_discards_parseable_answer(self):
        self.exercise('sys.exit(7)', 7, True)

    @unittest.skipUnless(os.name == 'posix', 'negative signal return codes are POSIX-specific')
    def test_signal_exit_discards_parseable_answer(self):
        self.exercise('os.kill(os.getpid(), signal.SIGTERM)', -signal.SIGTERM, True)


if __name__ == '__main__':
    unittest.main(verbosity=2)

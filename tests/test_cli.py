import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

APP = Path(__file__).resolve().parents[1] / 'app_fitnes.py'
HEADER = 'date,exercise,set,reps,weight,unit\n'


def cli(*args):
    return subprocess.run([sys.executable, str(APP), *map(str, args)],
                          capture_output=True, encoding='utf-8', check=False)


class CliTest(unittest.TestCase):
    def test_normalizes_weight_into_lossless_portable_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'log.csv'
            p.write_text(HEADER + '2026-01-03,Sentadilla,1,5,100,lb\n', encoding='utf-8-sig')
            r = cli('convert', p, '--to', 'json')
        self.assertEqual(r.returncode, 0, r.stderr)
        result = json.loads(r.stdout)
        self.assertEqual(result['schema_version'], 1)
        self.assertEqual(result['sets'], [{'date': '2026-01-03', 'exercise': 'Sentadilla', 'set': 1,
            'reps': 5, 'weight': '100', 'unit': 'lb', 'weight_kg': '45.359237'}])

    def test_validate_rejects_duplicate_with_line_number(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'log.csv'
            p.write_text(HEADER + '2026-01-03,Sentadilla,1,5,100,lb\n'
                         '2026-01-03,sentadilla,1,5,45,kg\n', encoding='utf-8')
            r = cli('validate', p)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, '')
        self.assertIn('CSV line 3: duplicate', r.stderr)

    def test_validate_reports_number_of_valid_sets(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'log.csv'
            p.write_text(HEADER + '2026-01-03,Remo,1,8,35.5,kg\n', encoding='utf-8')
            r = cli('validate', p)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), 'Valid sets: 1')

    def test_invalid_input_never_produces_partial_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'log.csv'
            p.write_text(HEADER + '2026-01-03,Remo,1,8,35.5,kg\n'
                         '2026-02-31,Remo,2,8,35.5,kg\n', encoding='utf-8')
            r = cli('convert', p)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, '')
        self.assertIn('CSV line 3', r.stderr)

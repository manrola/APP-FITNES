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

    def test_import_hevy_keeps_same_day_sessions_separate(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'hevy.csv'
            p.write_text('title,start_time,exercise_title,set_index,weight_lbs,reps\n'
                         'A,"6 Sep 2026, 18:00",Remo,0,100,8\n'
                         'B,2026-09-06 20:00:00,Remo,0,,8\n'
                         'C,"10 dic 2026, 17:49",Remo,0,44,5\n', encoding='utf-8')
            r = cli('import', p, '--source', 'hevy')
        self.assertEqual(r.returncode, 0, r.stderr)
        sets = json.loads(r.stdout)['sets']
        self.assertEqual([(x['date'], x['set'], x['weight_kg'], x['session_title']) for x in sets],
                         [('2026-09-06', 1, '45.359237', 'A'), ('2026-09-06', 1, '0', 'B'),
                          ('2026-12-10', 1, '19.95806428', 'C')])

    def test_import_strong_requires_explicit_units_when_absent(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'strong.csv'
            p.write_text('Date,Workout Name,Exercise Name,Set Order,Weight,Reps,Seconds\n'
                         '2026-02-01 09:00:00,A,Remo,1,100,8,\n'
                         '2026-02-01 09:00:00,A,Plancha,1,,,30\n', encoding='utf-8')
            rejected = cli('import', p, '--source', 'strong')
            r = cli('import', p, '--source', 'strong', '--weight-unit', 'lb')
        self.assertEqual(rejected.returncode, 2)
        self.assertIn('--weight-unit', rejected.stderr)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data['sets'][0]['weight_kg'], '45.359237')
        self.assertEqual(data['skipped_non_rep_rows'], 1)

    def test_import_current_strong_android_reads_weight_from_header(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'strong.csv'
            p.write_text('Date,Timezone,Workout,Workout Duration (s),Group,Exercise,Set,Weight (kg),Reps,'
                         'RPE,Distance (m),Duration (s),Rest Timer (s),Workout Notes,Exercise Notes\n'
                         '2026-03-02 07:05:00,Europe/Madrid (+01:00),Test,210,,Row,1,12,8,,,,120,,\n',
                         encoding='utf-8')
            r = cli('import', p, '--source', 'strong')
        self.assertEqual(r.returncode, 0, r.stderr)
        entry, = json.loads(r.stdout)['sets']
        self.assertEqual((entry['session_title'], entry['exercise'], entry['set'], entry['reps'],
                          entry['weight_kg'], entry['session_timezone']),
                         ('Test', 'Row', 1, 8, '12', 'Europe/Madrid (+01:00)'))

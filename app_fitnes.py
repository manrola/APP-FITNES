"""Convert strength-training log CSVs to portable JSON, entirely offline."""

import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys

FIELDS = ['date', 'exercise', 'set', 'reps', 'weight', 'unit']
LB_IN_KG = Decimal('0.45359237')


def load_sets(path):
    seen = set()
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source, strict=True)
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError(f'expected CSV columns: {", ".join(FIELDS)}')
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError('wrong number of columns')
                day = row['date'].strip()
                if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', day):
                    raise ValueError('expected date in YYYY-MM-DD format')
                date.fromisoformat(day)
                exercise = row['exercise'].strip()
                if not exercise:
                    raise ValueError('exercise cannot be empty')
                if any(not re.fullmatch(r'[0-9]{1,6}', row[k].strip()) for k in ('set', 'reps')):
                    raise ValueError('set and reps must be positive integers of at most six digits')
                number, reps = (int(row[k]) for k in ('set', 'reps'))
                if min(number, reps) < 1:
                    raise ValueError('set and reps must be positive')
                raw, unit = row['weight'].strip(), row['unit'].strip().lower()
                if not re.fullmatch(r'[0-9]{1,7}(?:\.[0-9]{1,8})?', raw) or unit not in ('kg', 'lb'):
                    raise ValueError('weight must be a nonnegative decimal with unit kg or lb')
                identity = day, exercise.casefold(), number
                if identity in seen:
                    raise ValueError('duplicate date, exercise and set')
                seen.add(identity)
                weight = Decimal(raw)
                kg = weight * LB_IN_KG if unit == 'lb' else weight
                yield dict(date=day, exercise=exercise, set=number, reps=reps,
                           weight=format(weight.normalize(), 'f'), unit=unit,
                           weight_kg=format(kg.normalize(), 'f'))
            except (ValueError, InvalidOperation) as exc:
                raise ValueError(f'CSV line {reader.line_num}: {exc}') from exc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    convert = commands.add_parser('convert', help='validate CSV and convert to JSON')
    convert.add_argument('input', type=Path)
    convert.add_argument('--to', choices=['json'], default='json')
    validate = commands.add_parser('validate', help='check a CSV without converting it')
    validate.add_argument('input', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'validate':
            print(f'Valid sets: {sum(1 for _ in load_sets(args.input))}')
        else:
            sets = list(load_sets(args.input))
            print(json.dumps({'schema_version': 1, 'sets': sets}, indent=2))
    except (OSError, ValueError, csv.Error) as exc:
        print(f'app-fitnes: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())

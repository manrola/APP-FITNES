"""Map documented Hevy and Strong export columns to the core set fields."""

import csv
from datetime import datetime
import re

MONTHS = {name: index for names in ('jan feb mar apr may jun jul aug sep oct nov dec',
                                    'ene feb mar abr may jun jul ago sept oct nov dic')
          for index, name in enumerate(names.split(), 1)}


def session_time(raw):
    raw = raw.strip()
    match = re.fullmatch(r'([0-9]{1,2}) ([A-Za-z]{3,4})\.? ([0-9]{4}), ([0-9]{2}):([0-9]{2})', raw)
    if match:
        day, month, year, hour, minute = match.groups()
        if month.lower() not in MONTHS:
            raise ValueError('unsupported month; use a Spanish or English Hevy export')
        return datetime(int(year), MONTHS[month.lower()], int(day), int(hour), int(minute))
    try:
        return datetime.fromisoformat(raw[:-1] + '+00:00' if raw.endswith('Z') else raw)
    except ValueError as exc:
        raise ValueError('unsupported session time; use ISO or a Spanish or English Hevy export') from exc


def import_sets(path, origin, weight_unit, normalize):
    hevy = origin == 'hevy'
    required = ({'title', 'start_time', 'exercise_title', 'set_index', 'reps'} if hevy else
                {'Date', 'Workout Name', 'Exercise Name', 'Set Order', 'Weight', 'Reps'})
    rows, seen, skipped = [], set(), 0
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        headers = set(names)
        if len(headers) != len(names):
            raise ValueError('duplicate CSV column names')
        android = not hevy and {'Workout', 'Exercise', 'Set'} <= headers
        header_unit = None
        if android:
            required = {'Date', 'Workout', 'Exercise', 'Set', 'Reps'}
        if missing := required - headers:
            raise ValueError('missing CSV columns: ' + ', '.join(sorted(missing)))
        weight_col = 'Weight'
        if hevy:
            if weight_unit:
                raise ValueError('--weight-unit is only available for Strong')
            columns = headers & {'weight_kg', 'weight_lbs'}
            if len(columns) != 1:
                raise ValueError('Hevy CSV needs exactly one of weight_kg or weight_lbs')
            weight_col = columns.pop()
        elif android:
            units = {'Weight (kg)': 'kg', 'Weight (lb)': 'lb', 'Weight (lbs)': 'lb'}
            columns = headers & units.keys()
            if len(columns) != 1:
                raise ValueError('Strong Android CSV needs exactly one weight column with units')
            weight_col = columns.pop()
            header_unit = units[weight_col]
            if weight_unit and weight_unit != header_unit:
                raise ValueError('--weight-unit conflicts with the Strong Android CSV header')
        elif 'Weight Unit' not in headers and not weight_unit:
            raise ValueError('Strong CSV has no Weight Unit column; specify --weight-unit kg or lb')
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError('wrong number of columns')
                reps = row['reps' if hevy else 'Reps'].strip()
                if not reps or re.fullmatch(r'0+', reps):
                    skipped += 1
                    continue
                when = session_time(row['start_time' if hevy else 'Date'])
                title = row['title' if hevy else 'Workout' if android else 'Workout Name'].strip()
                order = row['set_index' if hevy else 'Set' if android else 'Set Order'].strip()
                if hevy:
                    if not re.fullmatch(r'[0-9]{1,6}', order):
                        raise ValueError('set_index must be a nonnegative integer of at most six digits')
                    order = str(int(order) + 1)
                    unit = 'kg' if weight_col == 'weight_kg' else 'lb'
                else:
                    unit = header_unit or row.get('Weight Unit', '').strip().lower() or weight_unit
                    if not unit:
                        raise ValueError('missing weight unit; specify --weight-unit kg or lb')
                    if unit == 'lbs':
                        unit = 'lb'
                entry = normalize(dict(date=when.date().isoformat(), exercise=row['exercise_title' if hevy else 'Exercise' if android else 'Exercise Name'],
                                       set=order, reps=reps, weight=row[weight_col].strip() or '0', unit=unit))
                timezone = row.get('Timezone', '').strip() if android else ''
                key = when.isoformat(), timezone, title, entry['exercise'].casefold(), entry['set']
                if key in seen:
                    raise ValueError('duplicate session, exercise and set')
                seen.add(key)
                result = dict(entry, session_start=when.isoformat(), session_title=title)
                if timezone:
                    result['session_timezone'] = timezone
                rows.append(result)
            except ValueError as exc:
                raise ValueError(f'CSV line {reader.line_num}: {exc}') from exc
    return dict(schema_version=1, source=origin, skipped_non_rep_rows=skipped, sets=rows)

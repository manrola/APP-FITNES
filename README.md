# APP-FITNES

Offline CSV validator and JSON converter for strength-training logs. Keep a portable log that does not depend on a particular tracker. The CLI uses Python 3.10+ and its standard library; it makes no network requests and collects no data.

## Quick start / Inicio rápido

```sh
python app_fitnes.py validate examples/workout.csv
python app_fitnes.py convert examples/workout.csv > workout.json
```

La primera orden valida el CSV y cuenta sus series. La segunda conserva la unidad original y añade el peso equivalente en kg a un JSON versionado. El CSV de ejemplo es ficticio. No subas tus entrenamientos ni datos personales a incidencias públicas.

## Format v1

- Input: UTF-8 CSV (optional BOM) with exactly `date,exercise,set,reps,weight,unit` as column names, in any order. Dates use `YYYY-MM-DD`; exercise is a nonempty label. Set and reps are positive integers up to six digits. Weight is nonnegative, with up to seven integer digits and eight fractional digits; use a period as the separator and `kg` or `lb` as the unit. Use `0,kg` if no external load was logged.
- The log identifies a set by date, case-insensitive exercise label and set number. If you train the same exercise twice in one day, number its sets continuously. This version does not model distinct sessions or automatically detect other apps’ proprietary CSV formats.
- Output: a JSON object with `schema_version: 1` and an ordered `sets` array. The original `weight` and normalized `weight_kg` are decimal strings, so consumers can preserve decimal precision. A pound is exactly `0.45359237` kilograms.
- Invalid input returns exit code 2 and a diagnostic on stderr, without partial JSON. To preserve an existing export, validate first or redirect conversion to a new file, since shell redirection can truncate its target before execution.

## Importar exportaciones de Hevy y Strong

```sh
python app_fitnes.py import examples/hevy.csv --source hevy
python app_fitnes.py import examples/strong.csv --source strong --weight-unit lb
```

En Hevy, exporta desde Perfil → Ajustes → Exportar e importar datos. Se aceptan las columnas `weight_kg` y `weight_lbs`, con fecha ISO o de exportación en español o inglés. En Strong, exporta desde Ajustes → Export Data. En las exportaciones nuevas de Strong para Android, la unidad se lee de la cabecera (por ejemplo, `Weight (kg)`) y `Timezone`, si está presente, se conserva como `session_timezone` sin cambiar la hora local. En el formato anterior, si no está la columna `Weight Unit`, indica la unidad que usabas en la aplicación (`kg` o `lb`); nunca se adivina. Los ejemplos son ficticios y reproducen las columnas descritas en las [referencias de compatibilidad de Kinoku](https://kinoku.app/import-format) y [openGym](https://github.com/DuarteSantos8/openGym/blob/HEAD/docs/DATA_IMPORTS.md); no implican afiliación ni integración oficial.

La importación conserva el nombre y la hora de la sesión cuando vienen en el CSV; una fecha ISO sin hora se representa a medianoche sin zona horaria. Incluye series con repeticiones positivas; el JSON indica cuántas filas sin repeticiones se omitieron. No conserva notas, distancia, duración, RPE ni tipos de serie. Las cargas en blanco de series con repeticiones se representan como cero carga externa. Esta versión rechaza cargas negativas (por ejemplo, asistencia) y series con la misma sesión, ejercicio y número de serie; no modifica el CSV original.

## Tests and contributions

```sh
python -m unittest discover -s tests -v
```

To request support for another tracker, open an issue with a synthetic example of its headers and rows plus a link to public format documentation if available. Contributions should include a repeatable test. License: MIT.

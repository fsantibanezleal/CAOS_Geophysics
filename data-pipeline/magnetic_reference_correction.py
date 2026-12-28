"""Apply aligned, supplied magnetic reference channels to a bounded CSV.

No IGRF evaluation, base interpolation, leveling or covariance is inferred.
"""
import csv
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import re
from igrf14 import COEFFICIENT_SHA256, igrf14
from magnetic_shared_reference import shared_base_reference

COLUMNS = ('easting','northing','line_id','line_role','sensor_height_m','sample_order','total_nt','base_nt',
           'base_reference_nt','main_field_nt','total_sigma_nt','base_sigma_nt','base_reference_sigma_nt','main_field_sigma_nt')
NUMBER = re.compile(r'^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$', re.I)
IGRF_COLUMNS = tuple(c for c in COLUMNS if c != 'main_field_nt') + (
    'latitude_deg','longitude_deg','ellipsoidal_height_km','decimal_year')


def correct_igrf_csv(body: bytes, *, independent: bool, reference: str):
    if type(body) is not bytes or not 0 < len(body) <= 16*1048576:
        raise ValueError('Source must contain 1 byte to 16 MiB')
    reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig', 'strict'), newline=''))
    if reader.fieldnames is None or len(reader.fieldnames) != len(IGRF_COLUMNS) or set(reader.fieldnames) != set(IGRF_COLUMNS):
        raise ValueError('Invalid IGRF correction columns')
    converted, evaluations = io.StringIO(newline=''), []
    writer = csv.DictWriter(converted, fieldnames=COLUMNS, extrasaction='ignore')
    writer.writeheader()
    for index, row in enumerate(reader, 2):
        if index > 25001 or None in row or any(v is None for v in row.values()):
            raise ValueError('Invalid row count or shape')
        coordinates = []
        for key in IGRF_COLUMNS[-4:]:
            token = row[key].strip()
            if not NUMBER.fullmatch(token) or not math.isfinite(value := float(token)):
                raise ValueError(f'Row {index}: invalid {key}')
            coordinates.append(value)
        lat, lon, height, year = coordinates
        field = igrf14(lat, lon, height, year)
        evaluations.append(dict(latitude=lat, longitude=lon, heightKm=height, year=year, field=field))
        row['main_field_nt'] = str(field['total_nt'])
        writer.writerow(row)
    result = correct_reference_csv(converted.getvalue().encode('utf-8'), independent=independent, reference=reference)
    result['original_sha256'] = hashlib.sha256(body).hexdigest()
    result['mainFieldModel'] = dict(name='IGRF-14', coefficientSha256=COEFFICIENT_SHA256,
        coordinateSystem='WGS84 geodetic; east longitude; ellipsoidal height km', evaluations=evaluations)
    return result


def correct_reference_csv(body: bytes, *, independent: bool, reference: str):
    if independent is not True or not isinstance(reference,str) or not reference.strip():
        raise ValueError('Explicit independent errors and reference citation are required')
    if type(body) is not bytes or not 0 < len(body) <= 16*1048576:
        raise ValueError('Source must contain 1 byte to 16 MiB')
    reader = csv.DictReader(io.StringIO(body.decode('utf-8-sig', 'strict'), newline=''))
    if reader.fieldnames is None or len(reader.fieldnames)!=len(COLUMNS) or set(reader.fieldnames)!=set(COLUMNS):
        raise ValueError('Invalid correction columns')
    rows, seen = [], set()
    for index, row in enumerate(reader, 2):
        if index > 25001 or None in row or any(v is None for v in row.values()):
            raise ValueError('Invalid row count or shape')
        def number(key):
            token = row[key].strip()
            if not NUMBER.fullmatch(token) or not math.isfinite(value := float(token)):
                raise ValueError(f'Row {index}: invalid {key}')
            return value
        line, role, order = row['line_id'].strip(), row['line_role'].strip(), number('sample_order')
        key = role,line,order
        if not line or role not in ('flight','tie') or key in seen:
            raise ValueError(f'Row {index}: invalid line identity')
        seen.add(key)
        total, base, reference_field, main = (number(k) for k in ('total_nt','base_nt','base_reference_nt','main_field_nt'))
        sigmas = [number(k) for k in ('total_sigma_nt','base_sigma_nt','base_reference_sigma_nt','main_field_sigma_nt')]
        if min(sigmas)<0:
            raise ValueError(f'Row {index}: negative uncertainty')
        diurnal = base-reference_field
        corrected = total-diurnal
        anomaly, sigma = corrected-main, math.hypot(*sigmas)
        if not all(map(math.isfinite,(diurnal,corrected,anomaly,sigma))):
            raise ValueError(f'Row {index}: nonfinite result')
        rows.append(dict(line_id=line,line_role=role,easting=number('easting'),northing=number('northing'),
                         sensor_height_m=number('sensor_height_m'),sample_order=order,total_nt=total,base_nt=base,
                         base_reference_nt=reference_field,main_field_nt=main,total_sigma_nt=sigmas[0],base_sigma_nt=sigmas[1],
                         base_reference_sigma_nt=sigmas[2],main_field_sigma_nt=sigmas[3],diurnal_nt=diurnal,
                         corrected_total_nt=corrected,anomaly_nt=anomaly,sigma_nt=sigma))
    if not rows:
        raise ValueError('Empty correction input')
    return dict(schema='magnetic-field-correction-1',original_sha256=hashlib.sha256(body).hexdigest(),
                reference=reference.strip(),independent=True,rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--reference', required=True, help='Base and main-field model references')
    parser.add_argument('--independent', action='store_true', help='Confirm independent channel SDs')
    parser.add_argument('--igrf14', action='store_true', help='Evaluate IGRF-14 from geodetic position and decimal year columns')
    parser.add_argument('--shared-base-reference', action='store_true', help='Propagate one common base-reference error across rows')
    parser.add_argument('--output', type=Path, required=True, help='New JSON receipt path')
    args = parser.parse_args()
    try:
        with args.source.open('rb') as source:
            body = source.read(16*1048576+1)
        calculate = correct_igrf_csv if args.igrf14 else correct_reference_csv
        result = calculate(body, independent=args.independent, reference=args.reference)
        if args.shared_base_reference:
            result['sharedReference'] = shared_base_reference(result['rows'])
        encoded = json.dumps(result, allow_nan=False, separators=(',', ':')).encode('utf-8')
        with args.output.open('xb') as output:
            output.write(encoded)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f'Correction failed: {error}\n')


if __name__ == '__main__':
    main()

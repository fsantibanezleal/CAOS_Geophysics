"""Constant flight-line offsets from training tie intersections, with held-out ties."""
import math
import argparse
import hashlib
import json
from pathlib import Path


def level_magnetic_ties(crossings, flight_ids, heldout_tie_ids, max_height_difference):
    flights, heldout = set(flight_ids), set(heldout_tie_ids)
    if not flights or len(flights) != len(flight_ids) or not heldout or len(heldout) != len(heldout_tie_ids):
        raise ValueError('Declare distinct flight lines and held-out reference ties')
    if not math.isfinite(max_height_difference) or max_height_difference < 0:
        raise ValueError('Declare a nonnegative height tolerance in metres')
    pairs = []
    for c in crossings:
        if (not all(math.isfinite(c[k]) for k in ('easting_m','northing_m','value_a','value_b',
                'sensor_height_difference_a_minus_b_m')) or
                {c['role_a'],c['role_b']} != {'flight','tie'}):
            raise ValueError('Expected finite flight/tie crossover values')
        a_flight = c['role_a'] == 'flight'
        flight, tie = (c['line_a'],c['line_b']) if a_flight else (c['line_b'],c['line_a'])
        if flight not in flights or not tie:
            raise ValueError('Unknown flight or empty tie')
        pairs.append(dict(flight=flight,tie=tie,easting_m=c['easting_m'],northing_m=c['northing_m'],
            heightDifference=abs(c['sensor_height_difference_a_minus_b_m']),
            difference=(c['value_a']-c['value_b'])*(1 if a_flight else -1)))
    ties = {p['tie'] for p in pairs}
    if not heldout <= ties or not ties-heldout:
        raise ValueError('Hold out known ties and retain a training tie')
    stats = {f: [0.,0] for f in flight_ids}
    for p in pairs:
        if p['tie'] not in heldout and p['heightDifference'] <= max_height_difference:
            stats[p['flight']][0] += p['difference']
            stats[p['flight']][1] += 1
    offsets = [dict(flight=f,trainingCount=stats[f][1],offset=stats[f][0]/stats[f][1] if stats[f][1] else None)
               for f in flight_ids]
    by_flight = {o['flight']:o['offset'] for o in offsets}
    residuals = []
    for p in pairs:
        offset = by_flight[p['flight']]
        residuals.append(dict(**p,partition='heldout' if p['tie'] in heldout else 'training',
            correctedDifference=None if p['heightDifference'] > max_height_difference or offset is None
            else p['difference']-offset))
    validation = [p for p in residuals if p['partition']=='heldout' and p['correctedDifference'] is not None]

    def rmse(values):
        return math.sqrt(sum(v*v for v in values)/len(values)) if values else None

    return dict(schema='magnetic-tie-leveling-1',method='constant flight offset; unweighted training crossover mean; ties fixed',
        maxHeightDifference=max_height_difference,heldoutTieIds=list(heldout_tie_ids),offsets=offsets,residuals=residuals,
        validation=dict(total=sum(p['partition']=='heldout' for p in residuals),supported=len(validation),
            beforeRmse=rmse([p['difference'] for p in validation]),afterRmse=rmse([p['correctedDifference'] for p in validation])))


def leveled_samples(samples, fit):
    offsets = {o['flight']: o['offset'] for o in fit['offsets']}
    result = []
    for sample in samples:
        offset = offsets.get(sample['line_id']) if sample['role']=='flight' else 0.
        if offset is None:
            raise ValueError(f"Flight {sample['line_id']} has no training crossover")
        result.append(dict(sample, value=sample['value']-offset))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result', type=Path, required=True, help='M03 result JSON with survey_samples')
    parser.add_argument('--heldout-tie', action='append', required=True)
    parser.add_argument('--max-height-difference', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New JSON receipt')
    args = parser.parse_args()
    try:
        with args.result.open('rb') as stream:
            body = stream.read(256*1048576+1)
        if len(body)>256*1048576:
            raise ValueError('Result exceeds 256 MiB')
        result = json.loads(body)
        if result.get('schema')!='magnetic-flightline-process-result-2':
            raise ValueError('Expected M03 v2 result')
        crossings = result['geometry_qc']['crossover_interpolation_qc']['crossings']
        samples = result['survey_samples']
        flights = sorted({s['line_id'] for s in samples if s['role']=='flight'})
        fit = level_magnetic_ties(crossings, flights, args.heldout_tie, args.max_height_difference)
        fit['parentResultSha256'] = hashlib.sha256(body).hexdigest()
        encoded = json.dumps(fit, allow_nan=False, separators=(',',':')).encode()
        with args.output.open('xb') as out:
            out.write(encoded)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f'Leveling failed: {error}\n')


if __name__ == '__main__':
    main()

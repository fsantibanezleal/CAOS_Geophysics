"""Geometry-first supplied M02 intake. No correction, fitting or field certification."""
import csv
import hashlib
import io
import json
import math
import re
import numpy as np

import gravity_survey_l2 as survey
from gravity_forward import FRAME, ENGINE

GEOMETRY_HEADER = ('station_id', 'group_id', 'east_m', 'north_m', 'up_m',
                   'excluded', 'reason', 'background_mgal_up')
TOPICS = ('rights', 'geometry', 'processing', 'uncertainty', 'background', 'prior', 'independence')
ATTACHMENTS = dict(rights=('licence',), geometry=('survey_geometry', 'transform'),
    processing=('correction_history', 'parent_lineage'), uncertainty=('uncertainty_model',),
    background=('background_definition',), prior=('prior_basis',), independence=('split_basis',))
CORRECTIONS = ('normal_gravity', 'tide', 'drift', 'elevation', 'plate', 'terrain', 'reference')
FACTORS = {'mGal': 1., 'microGal': .001, 'm/s2': 100000.}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode('utf-8')


def document(raw, limit=1_048_576):
    if type(raw) is not bytes or len(raw) > limit:
        raise ValueError('document: bounded bytes required')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('document: duplicate JSON key')
            result[key] = value
        return result
    def reject(_):
        raise ValueError('document: nonfinite JSON')
    def integer(text):
        if len(text) > 21 or int(text).bit_length() > 64:
            raise ValueError('document: integer exceeds 64 bits')
        return int(text)
    try:
        result = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=reject, parse_int=integer)
    except RecursionError:
        raise ValueError('document: nesting exceeds limit') from None
    count = 0
    def bounded(item, depth):
        nonlocal count
        count += 1
        if depth > 16 or count > 300_000:
            raise ValueError('document: depth or item count exceeds limit')
        if type(item) is dict:
            for child in item.values():
                bounded(child, depth + 1)
        elif type(item) is list:
            for child in item:
                bounded(child, depth + 1)
    bounded(result, 0)
    canonical(result)  # also rejects numeric overflow such as 1e999
    return result


def normalization(unit, positive):
    if unit not in FACTORS or positive not in ('up', 'down'):
        raise ValueError('normalization: explicit supported unit and sign required')
    return dict(input_unit=unit, input_positive=positive, output_unit='mGal',
                output_positive='up', factor=FACTORS[unit] * (1 if positive == 'up' else -1))


def number(text, field):
    if type(text) is not str or re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?', text) is None:
        raise ValueError(field + ': decimal number required')
    try:
        value = float(text)
    except (ValueError, TypeError):
        raise ValueError(field + ': finite number required') from None
    if not math.isfinite(value):
        raise ValueError(field + ': finite number required')
    return value


def numeric_vector(value, field):
    if type(value) is not list or not 1 <= len(value) <= 4096 or any(type(v) not in (int, float) for v in value):
        raise ValueError(field + ': bounded numeric array required')
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(field + ': finite values required')
    return result


def native_prior(meta, plan):
    prior = dict(meta['prior'])
    survey._keys(prior, ('lower_kg_m3', 'upper_kg_m3', 'start_kg_m3', 'reference_kg_m3',
                        'density_scale_kg_m3', 'lengths_m', 'basis', 'reference_in_smooth', 'spatial_weights'), 'prior')
    for key in ('lower_kg_m3', 'upper_kg_m3', 'start_kg_m3', 'reference_kg_m3', 'lengths_m'):
        prior[key] = numeric_vector(prior[key], 'prior.' + key)
    count = len(plan['geometry']['active_cell_indices'])
    if any(prior[k].shape != (count,) for k in ('lower_kg_m3', 'upper_kg_m3', 'start_kg_m3', 'reference_kg_m3')):
        raise ValueError('prior: one density value per active cell required')
    if np.any(prior['lower_kg_m3'] >= prior['upper_kg_m3']) or any(
            np.any(prior[k] < prior['lower_kg_m3']) or np.any(prior[k] > prior['upper_kg_m3'])
            for k in ('start_kg_m3', 'reference_kg_m3')):
        raise ValueError('prior: strict bounds and in-bound start/reference required')
    if prior['lengths_m'].shape != (3,) or np.any(prior['lengths_m'] <= 0):
        raise ValueError('prior: three positive physical lengths required')
    survey._float(prior['density_scale_kg_m3'], 'prior.density_scale_kg_m3', positive=True)
    survey._text(prior['basis'], 'prior.basis')
    if prior['reference_in_smooth'] is not True or prior['spatial_weights'] != 'none':
        raise ValueError('prior: reference_in_smooth=true and spatial_weights=none required')
    prior['geometry_sha256'] = survey._digest(plan['geometry'])
    return prior


def table(raw, header):
    if type(raw) is not bytes or len(raw) > 4_194_304 or b'\r' in raw or raw.startswith(b'\xef\xbb\xbf') or not raw.endswith(b'\n'):
        raise ValueError('CSV: UTF-8 without BOM, LF endings and bounded bytes required')
    rows = csv.reader(io.StringIO(raw.decode('utf-8'), newline=''), strict=True)
    if next(rows, None) != list(header):
        raise ValueError('CSV: exact header required: ' + ','.join(header))
    result = []
    for row in rows:
        if len(result) >= 2048 or len(row) != len(header):
            raise ValueError('CSV: row limit or column count')
        result.append(row)
    if not result:
        raise ValueError('CSV: empty')
    return result


def evidence_records(meta, geometry_raw, records, artifacts):
    """Records are keyed by topic and contain the exact supporting bytes."""
    source = meta['source']
    survey._keys(meta['evidence'], TOPICS, 'evidence')
    survey._keys(records, TOPICS, 'evidence records')
    details = {}
    for topic in TOPICS:
        raw = records[topic]
        if type(raw) is not bytes or len(raw) > 1_048_576 or sha(raw) != meta['evidence'][topic]:
            raise ValueError('evidence.' + topic + ': missing or digest mismatch')
        record = document(raw)
        survey._keys(record, ('schema', 'topic', 'source_id', 'raw_sha256', 'statement', 'details', 'attachments'), topic)
        if (record['schema'] != 'gravity-m02-field-evidence-1' or record['topic'] != topic
                or record['source_id'] != source['source_id'] or record['raw_sha256'] != source['raw_sha256']):
            raise ValueError('evidence.' + topic + ': source binding mismatch')
        survey._text(record['statement'], topic + '.statement')
        survey._keys(record['attachments'], ATTACHMENTS[topic], topic + '.attachments')
        for role, digest in record['attachments'].items():
            survey._sha(digest, topic + '.' + role)
            raw_artifact = artifacts.get(digest)
            if type(raw_artifact) is not bytes or not 0 < len(raw_artifact) <= 16_777_216 or sha(raw_artifact) != digest:
                raise ValueError('evidence.' + topic + '.' + role + ': supporting bytes missing or changed')
        if type(record['details']) is not dict:
            raise ValueError('evidence.' + topic + ': structured details required')
        details[topic] = record['details']
    if source['processing_sha256'] != meta['evidence']['processing'] or source['transform_sha256'] != meta['evidence']['geometry']:
        raise ValueError('source: processing or geometry evidence hash mismatch')
    if details['rights'] != {'rights': source['rights']}:
        raise ValueError('rights: evidence must match declared rights')
    geom = details['geometry']
    survey._keys(geom, ('geometry_sha256', 'horizontal_reference', 'vertical_reference',
                        'surface_policy', 'projection_error_assessment'), 'geometry evidence')
    if (geom['geometry_sha256'] != sha(geometry_raw) or geom['horizontal_reference'] != source['horizontal_reference']
            or geom['vertical_reference'] != source['vertical_reference']):
        raise ValueError('geometry: evidence must bind metric geometry and both datums')
    for key in ('surface_policy', 'projection_error_assessment'):
        survey._text(geom[key], 'geometry.' + key)
    proc = details['processing']
    survey._keys(proc, ('processing_kind', 'quantity', 'reference_description', 'normalization', 'corrections'), 'processing evidence')
    recipe = normalization(source['original_acceleration_unit'], source['original_vertical_positive'])
    if (any(proc[k] != source[k] for k in ('processing_kind', 'quantity', 'reference_description'))
            or proc['normalization'] != recipe or source['normalization_sha256'] != sha(canonical(recipe))):
        raise ValueError('processing: source or normalization mismatch')
    survey._keys(proc['corrections'], CORRECTIONS, 'correction history')
    for key, item in proc['corrections'].items():
        survey._keys(item, ('state', 'basis'), 'correction.' + key)
        survey._enum(item['state'], ('applied_upstream', 'not_applicable'), 'correction.' + key)
        survey._text(item['basis'], 'correction.' + key + '.basis')
    noise = meta['noise']
    survey._keys(noise, ('kind', 'basis', 'citation', 'cross_partition_dependence'), 'noise')
    survey._keys(details['uncertainty'], (*noise.keys(), 'original_unit', 'covariance_sha256'), 'uncertainty evidence')
    if any(details['uncertainty'][k] != v for k, v in noise.items()) or details['uncertainty']['original_unit'] != recipe['input_unit']:
        raise ValueError('uncertainty: evidence mismatch')
    survey._enum(noise['kind'], ('diagonal_sd', 'full_covariance'), 'noise.kind')
    survey._enum(noise['basis'], ('measured_gaussian', 'propagated_independent_gaussian'), 'noise.basis')
    survey._enum(noise['cross_partition_dependence'], ('declared_absent',), 'noise.cross_partition_dependence')
    survey._text(noise['citation'], 'noise.citation')
    if noise['kind'] == 'full_covariance':
        survey._sha(details['uncertainty']['covariance_sha256'], 'covariance_sha256')
    elif details['uncertainty']['covariance_sha256'] is not None:
        raise ValueError('uncertainty: diagonal SD cannot declare a covariance file')
    if details['background'] != {'geometry_sha256': sha(geometry_raw), 'quantity': 'fixed_gz_up_mgal'}:
        raise ValueError('background: fixed source-bound upward mGal values required')
    if details['prior'] != {'prior_sha256': sha(canonical(meta['prior']))}:
        raise ValueError('prior: evidence must bind the supplied prior')
    if details['independence'] != {'split_sha256': sha(canonical(meta['split'])), 'basis': 'declared_absent'}:
        raise ValueError('independence: evidence must bind the split policy')
    return details, recipe


def _plan(metadata_raw, geometry_raw, records, artifacts):
    meta = document(metadata_raw)
    survey._keys(meta, ('schema', 'source', 'mesh', 'split', 'prior', 'noise', 'evidence'), 'metadata')
    if meta['schema'] != 'gravity-m02-field-metadata-1':
        raise ValueError('metadata: unsupported schema')
    survey._keys(meta['source'], survey.SOURCE_KEYS, 'source')
    survey._enum(meta['source']['source_kind'], ('field', 'user_upload'), 'source.kind')
    details, recipe = evidence_records(meta, geometry_raw, records, artifacts)
    rows = table(geometry_raw, GEOMETRY_HEADER)
    xyz, excluded, reasons, background = [], [], [], []
    for row in rows:
        if row[5] not in ('true', 'false'):
            raise ValueError('geometry.excluded: use true or false')
        xyz.append([number(v, 'geometry.coordinate') for v in row[2:5]])
        excluded.append(row[5] == 'true')
        reasons.append(row[6])
        background.append(number(row[7], 'background'))
    mesh = meta['mesh']
    survey._keys(mesh, ('origin_m', 'hx_m', 'hy_m', 'hz_m', 'active'), 'mesh')
    if type(mesh['active']) is not list or any(type(v) is not bool for v in mesh['active']):
        raise ValueError('mesh.active: booleans required')
    native_mesh = {k: np.asarray(v, dtype=bool) if k == 'active' else numeric_vector(v, 'mesh.' + k)
                   for k, v in mesh.items()}
    split = meta['split']
    survey._keys(split, ('policy', 'block_origin_m', 'block_size_m', 'buffer_m', 'seed'), 'split')
    native_split = dict(split, block_origin_m=numeric_vector(split['block_origin_m'], 'split.block_origin_m'),
                        block_size_m=numeric_vector(split['block_size_m'], 'split.block_size_m'))
    request = dict(schema='gravity-survey-l2-plan-request-1', source=meta['source'], frame=dict(FRAME),
        mesh=native_mesh, split=native_split, engine=ENGINE, background_mgal=np.asarray(background),
        stations=dict(station_ids=tuple(r[0] for r in rows), partition_group_ids=tuple(r[1] for r in rows),
            receivers_m=np.asarray(xyz), excluded=np.asarray(excluded), exclusion_reasons=tuple(reasons)))
    plan = survey.plan_gravity_l2(request)
    native_prior(meta, plan)
    return meta, details, recipe, rows, plan


def seal(metadata_raw, geometry_raw, records, artifacts):
    meta, _, _, _, plan = _plan(metadata_raw, geometry_raw, records, artifacts)
    return _seal_plan(metadata_raw, geometry_raw, meta, plan)


def _seal_plan(metadata_raw, geometry_raw, meta, plan):
    body = dict(schema='gravity-m02-field-seal-1', metadata_sha256=sha(metadata_raw),
        geometry_sha256=sha(geometry_raw), evidence=meta['evidence'], plan_sha256=plan['plan_sha256'],
        development_rows=plan['development_rows'].tolist(), outer_rows=plan['outer_rows'].tolist(),
        embargo_rows=plan['embargo_rows'].tolist(), folds=[
            {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in fold.items()} for fold in plan['folds']])
    return canonical(body | {'seal_sha256': sha(canonical(body))})


def prepare(metadata_raw, geometry_raw, sealed, records, artifacts, acquisition, covariance=None):
    """Return a compact native development request and custody receipt. Never score outer rows."""
    meta, details, recipe, geom_rows, plan = _plan(metadata_raw, geometry_raw, records, artifacts)
    if _seal_plan(metadata_raw, geometry_raw, meta, plan) != sealed:
        raise ValueError('seal: metadata, evidence, geometry or split changed; create a new study')
    source = meta['source']
    if len(acquisition) != source['raw_bytes'] or sha(acquisition) != source['raw_sha256']:
        raise ValueError('acquisition: bytes differ from sealed source identity')
    diagonal = meta['noise']['kind'] == 'diagonal_sd'
    rows = table(acquisition, ('station_id', 'gravity', 'sd') if diagonal else ('station_id', 'gravity'))
    if [r[0] for r in rows] != [r[0] for r in geom_rows]:
        raise ValueError('acquisition: station order differs from sealed geometry')
    dev = plan['development_rows']
    factor = recipe['factor']
    values = np.asarray([number(rows[i][1], 'development.gravity') * factor for i in dev])
    if diagonal:
        if covariance is not None:
            raise ValueError('uncertainty: unexpected covariance')
        noise_values = np.asarray([number(rows[i][2], 'development.sd') * abs(factor) for i in dev])
    else:
        if covariance is None or sha(covariance) != details['uncertainty']['covariance_sha256']:
            raise ValueError('uncertainty: covariance bytes missing or changed')
        cov = document(covariance, 8_388_608)
        survey._keys(cov, ('station_ids', 'values'), 'covariance')
        n = len(rows)
        if n > 512 or cov['station_ids'] != [r[0] for r in geom_rows]:
            raise ValueError('covariance: maximum 512 stations and exact station order required')
        if (type(cov['values']) is not list or len(cov['values']) != n or any(
                type(row) is not list or len(row) != n or any(type(v) not in (int, float) for v in row)
                for row in cov['values'])):
            raise ValueError('covariance: numeric square matrix required')
        full = np.asarray(cov['values'], dtype=np.float64)
        if full.shape != (n, n) or not np.isfinite(full).all() or not np.array_equal(full, full.T):
            raise ValueError('covariance: finite symmetric square matrix required')
        from gravity_l2 import _weights
        _weights(dict(kind='full_covariance', values=full), np.arange(n, dtype=np.int64))
        pairs = [(dev, plan['outer_rows'])]
        pairs.extend((f['fit_rows'], f['validation_rows']) for f in plan['folds'])
        if any(np.any(full[np.ix_(a, b)] != 0.) for a, b in pairs):
            raise ValueError('covariance: cross-partition dependence contradicts declared independence')
        noise_values = full[np.ix_(dev, dev)] * factor**2
    observed = dict(rows=dev.copy(), gz_up_mgal=values, acceleration_unit='mGal', vertical_positive='up')
    observed['values_sha256'] = survey._digest(observed)
    noise = dict(meta['noise'], values=noise_values, unit='mGal' if diagonal else 'mGal^2')
    noise['values_sha256'] = survey._digest({k: noise[k] for k in ('kind', 'unit', 'values')} | {'rows': dev})
    prior = native_prior(meta, plan)
    import gravity_l2 as l2
    request = dict(schema='gravity-survey-l2-calibration-request-1', plan=plan, observations=observed,
        noise=noise, prior=prior, runtime_epoch=l2.RUNTIME_EPOCH,
        policy=dict(name='ordinary-l2-beta-grid-1', beta_candidates=l2.BETA_CANDIDATES,
                    optimizer=l2.OPTIMIZER_POLICY, training='not_applicable_classical'))
    l2._admit_calibration(request)
    receipt = dict(schema='gravity-m02-field-handoff-1', seal_sha256=sha(sealed),
        source_sha256=sha(acquisition), plan_sha256=plan['plan_sha256'],
        calibration_sha256=survey._digest(request), development_rows=len(dev),
        outer_rows=len(plan['outer_rows']), field_verified=False, method_accepted=False,
        outer_observations_numerically_parsed=False, status='independent_review_required')
    return request, canonical(receipt | {'receipt_sha256': sha(canonical(receipt))})

"""Two-stage, local-only field intake with explicit evidence and covariance custody."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re

import numpy as np

import magnetic_survey_intake as legacy
from magnetic_likelihood import GaussianWhitener
from magnetic_survey import plan_geometry
from magnetic_survey_json import canonical, digest, parse_request

TOPICS = ('rights', 'geometry', 'inducing_field', 'processing', 'uncertainty', 'independent_holdout')
HASH = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)
BASE = ['row_id', 'group_id', 'easting_m', 'northing_m', 'up_m', 'qc_reason']


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw, limit=1_048_576):
    from magnetic_survey_json import _Lexer
    return _Lexer(raw, max_bytes=limit, defer=False).document()


def table(raw, expected):
    if type(raw) is not bytes or len(raw) > 4_194_304 or b'\r' in raw or not raw.endswith(b'\n') or raw.startswith(b'\xef\xbb\xbf'):
        raise ValueError('field_table_encoding_or_size')
    reader = csv.reader(io.StringIO(raw.decode('utf-8'), newline=''), strict=True)
    if next(reader, None) != expected:
        raise ValueError('field_table_header')
    rows = []
    for row in reader:
        if len(rows) >= 2048 or len(row) != len(expected):
            raise ValueError('field_table_shape')
        rows.append(row)
    if not rows:
        raise ValueError('field_table_empty')
    return rows


def csv_bytes(header, rows):
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def headers(meta):
    if meta['source']['kind'] != 'field':
        raise ValueError('field_source_required')
    if meta['quantity'] not in legacy._QUANTITIES:
        raise ValueError('field_quantity')
    if meta['timestamp_policy'] not in ('recorded_utc', 'unavailable_declared'):
        raise ValueError('field_timestamp_policy')
    geometry = BASE + (['timestamp_utc'] if meta['timestamp_policy'] == 'recorded_utc' else [])
    return geometry, list(legacy._QUANTITIES[meta['quantity']][1])


def _plan(metadata_raw, geometry_raw):
    meta = document(metadata_raw)
    geom_header, components = headers(meta)
    rows = table(geometry_raw, geom_header)
    # Structural placeholders are used only to invoke the existing geometry
    # parser. They are never exported or passed to a fit.
    header = geom_header + components + ['sd_'+c for c in components]
    structural = csv_bytes(header, (r + ['0']*len(components) + ['1']*len(components) for r in rows))
    raw, _, _ = legacy.assemble(metadata_raw, structural)
    plan = plan_geometry(parse_request(raw))
    return meta, rows, plan


def seal(metadata_raw, geometry_raw):
    meta, rows, plan = _plan(metadata_raw, geometry_raw)
    body = dict(schema='magnetic-field-geometry-seal-1', source_id=meta['source']['id'],
        metadata_sha256=sha(metadata_raw), geometry_sha256=sha(geometry_raw),
        geometry_seal_sha256=plan['identity']['seal_sha256'],
        partition_sha256=plan['partition']['sha256'], rows=len(rows),
        local_processing_declared=plan['eligibility']['local_processing'])
    return canonical(body | {'receipt_sha256': digest(body)})


def verify_seal(metadata_raw, geometry_raw, seal_raw):
    if seal(metadata_raw, geometry_raw) != seal_raw:
        raise ValueError('field_geometry_seal_mismatch')
    return document(seal_raw)


def assess(metadata_raw, evidence_raw, evidence_directory):
    meta = document(metadata_raw)
    headers(meta)
    evidence = document(evidence_raw)
    legacy._keys(evidence, 'schema source_id topics', 'field evidence')
    if evidence['schema'] != 'magnetic-field-evidence-1' or evidence['source_id'] != meta['source']['id']:
        raise ValueError('field_evidence_identity')
    legacy._keys(evidence['topics'], ' '.join(TOPICS), 'field evidence topics')
    blockers, checks = [], {}
    root = Path(evidence_directory).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('field_evidence_directory')
    def verify_file(claimed):
        if type(claimed) is not str or not HASH.fullmatch(claimed):
            raise ValueError('field_evidence_hash')
        path = root/(claimed+'.bin')
        if path.is_symlink() or not path.is_file() or path.resolve().parent != root or path.stat().st_size > 16*1024*1024:
            raise ValueError('field_evidence_file')
        if sha(path.read_bytes()) != claimed:
            raise ValueError('field_evidence_bytes_mismatch')
    # The frame transform is a separate required source-bound record.
    transform = meta['frame']['transform_sha256']
    if type(transform) is not str or not HASH.fullmatch(transform):
        raise ValueError('field_frame_transform_hash')
    if (root/(transform+'.bin')).exists():
        verify_file(transform)
    else:
        blockers.append('frame_transform_evidence')
    for topic in TOPICS:
        item = evidence['topics'][topic]
        legacy._keys(item, 'status citation rationale sha256', topic)
        if item['status'] not in ('documented', 'unknown', 'ineligible'):
            raise ValueError('field_evidence_status')
        if any(type(item[k]) is not str or not item[k].strip() or len(item[k].encode()) > 2048
               for k in ('citation', 'rationale')):
            raise ValueError('field_evidence_explanation')
        claimed = item['sha256']
        verified = False
        if claimed is not None:
            verify_file(claimed)
            verified = True
        if topic == 'inducing_field' and item['status'] == 'documented' and claimed != meta['inducing_field']['source_sha256']:
            blockers.append('inducing_field_source_mismatch')
        if item['status'] != 'documented' or not verified:
            blockers.append(topic)
        checks[topic] = dict(status=item['status'], evidence_bytes_verified=verified,
                             citation=item['citation'], rationale=item['rationale'], sha256=claimed)
    if meta['source']['rights'] == 'unresolved':
        blockers.append('rights_unresolved')
    if meta['noise']['basis'] == 'explicit_conditional_gaussian':
        blockers.append('conditional_noise_not_field_evidence')
    if meta['noise']['cross_partition_dependence'] != 'declared_absent':
        blockers.append('cross_partition_dependence')
    return dict(schema='magnetic-field-eligibility-screen-1', source_id=meta['source']['id'],
        metadata_sha256=sha(metadata_raw), evidence_sha256=sha(evidence_raw), checks=checks,
        blockers=blockers, status='blocked' if blockers else 'independent_review_required',
        field_source_verified=False, predictive_accepted=False)


def prepare(metadata_raw, geometry_raw, seal_raw, acquisition_raw, evidence_raw,
            evidence_directory, covariance_raw=None):
    sealed = verify_seal(metadata_raw, geometry_raw, seal_raw)
    assessment = assess(metadata_raw, evidence_raw, evidence_directory)
    if assessment['blockers']:
        raise ValueError('field_evidence_blocked:' + ','.join(assessment['blockers']))
    meta = document(metadata_raw)
    geom_header, components = headers(meta)
    geometry_rows = table(geometry_raw, geom_header)
    cov = covariance_raw is not None
    header = geom_header + components + ([] if cov else ['sd_'+c for c in components])
    rows = table(acquisition_raw, header)
    k = len(geom_header)
    if [r[:k] for r in rows] != geometry_rows:
        raise ValueError('field_acquisition_geometry_changed')
    if cov:
        if len(covariance_raw) > 8_388_608:
            raise ValueError('field_covariance_size')
        d = len(rows)*len(components)
        if d > 512:
            raise ValueError('field_covariance_dimension')
        covariance = document(covariance_raw, 8_388_608)
        legacy._keys(covariance, 'row_ids component_order values', 'field covariance')
        if covariance['row_ids'] != [r[0] for r in rows] or covariance['component_order'] != components:
            raise ValueError('field_covariance_order')
        values = covariance['values']
        if type(values) is not list or len(values) != d*d or any(type(v) not in (int, float) for v in values):
            raise ValueError('field_covariance_shape')
        noise = np.asarray(values, dtype=np.float64).reshape(d, d)
        GaussianWhitener('full_covariance', noise, np.arange(d, dtype=np.int64))
        internal = csv_bytes(geom_header+components+['sd_'+c for c in components],
                             (r+['1']*len(components) for r in rows))
    else:
        if any(legacy._number(v) <= 0 for row in rows for v in row[k+len(components):]):
            raise ValueError('field_standard_deviation')
        internal = acquisition_raw
    raw, normalized, _ = legacy.assemble(metadata_raw, internal)
    request = json.loads(raw)
    acquisition_sha = sha(acquisition_raw)
    # The local solver's original is the lossless normalized observation CSV.
    # The full supplied acquisition remains bound by the intake receipt.
    if cov:
        request['noise'].update(kind='full_covariance', unit='nT^2',
            values=legacy._descriptor('float64', [d, d], values))
    raw = canonical(request)
    plan = plan_geometry(parse_request(raw))
    if (plan['identity']['seal_sha256'] != sealed['geometry_seal_sha256']
            or plan['partition']['sha256'] != sealed['partition_sha256']
            or not plan['eligibility']['local_processing']):
        raise ValueError('field_final_seal_or_rights')
    # Validate only the supplied uncertainty contract. No observations are scored.
    if cov:
        # An absent cross-partition dependence declaration is testable for a
        # supplied covariance. Never discard or zero a nonzero cross term.
        partition = plan['partition']
        pairs = [(partition['development_rows']['data'], partition['outer_rows']['data'])]
        pairs.extend((f['fit_rows']['data'], f['validation_rows']['data']) for f in partition['folds'])
        c = len(components)
        for left, right in pairs:
            li = (np.asarray(left, dtype=np.int64)[:, None]*c + np.arange(c)).ravel()
            ri = (np.asarray(right, dtype=np.int64)[:, None]*c + np.arange(c)).ravel()
            if np.any(noise[np.ix_(li, ri)] != 0.):
                raise ValueError('field_covariance_cross_partition')
    if not cov:
        d = len(rows)*len(components)
        GaussianWhitener('diagonal_sd', np.asarray(request['noise']['values']['data'],
            dtype=np.float64).reshape(len(rows), len(components)), np.arange(d, dtype=np.int64))
    receipt = dict(schema='magnetic-field-intake-1', inputs=dict(metadata_sha256=sha(metadata_raw),
        geometry_sha256=sha(geometry_raw), seal_sha256=sha(seal_raw), acquisition_sha256=acquisition_sha,
        evidence_sha256=sha(evidence_raw), covariance_sha256=sha(covariance_raw) if cov else None),
        normalized_observations_sha256=sha(normalized), request_sha256=sha(raw), geometry_seal_sha256=plan['identity']['seal_sha256'],
        partition_sha256=plan['partition']['sha256'], assessment=assessment,
        field_source_verified=False, predictive_accepted=False, online_admitted=False)
    return raw, canonical(receipt | {'receipt_sha256': digest(receipt)})


def normalized_observations(metadata_raw, acquisition_raw, covariance=False):
    """Lossless observation CSV for the existing local solver's original-byte verifier."""
    meta = document(metadata_raw)
    geometry_header, components = headers(meta)
    expected = geometry_header + components + ([] if covariance else ['sd_'+c for c in components])
    rows = table(acquisition_raw, expected)
    k = len(geometry_header)
    return csv_bytes(['row_id', *components], ([r[0], *r[k:k+len(components)]] for r in rows))

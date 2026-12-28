"""Authored software controls for the M02 intake, never measured field evidence."""
import csv
import io
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import gravity_m02_field_intake as field
import gravity_survey_l2 as survey


def csv_bytes(header, rows):
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue().encode()


def control(*, covariance=False, poisoned=(), cross=False):
    """Entirely authored geometry and values, with software-only attestations."""
    geometry = csv_bytes(field.GEOMETRY_HEADER, (
        (f's{i}:{j}', f'line:{j}', i*100.-550., j*100.-550., 100., 'false', '', 0.)
        for j in range(12) for i in range(12)))
    ids = [f's{i}:{j}' for j in range(12) for i in range(12)]
    acquisition = csv_bytes(('station_id', 'gravity') if covariance else ('station_id', 'gravity', 'sd'),
        ((station, 'SEALED' if n in poisoned else '1250', *(() if covariance else ('20',)))
         for n, station in enumerate(ids)))
    matrix = np.eye(144).tolist()
    if cross:
        i, j = cross
        matrix[i][j] = matrix[j][i] = .1
    cov = field.canonical(dict(station_ids=ids, values=matrix)) if covariance else None
    recipe = field.normalization('microGal', 'down')
    source = dict(source_id='authored-control', source_kind='user_upload',
        raw_sha256=field.sha(acquisition), raw_bytes=len(acquisition), citation='Authored software control only',
        rights='private_only', processing_sha256='0'*64, processing_kind='provider_declared_derivative',
        quantity='processed_gravity_anomaly', reference_description='Authored zero background',
        original_acceleration_unit='microGal', original_vertical_positive='down',
        normalization_sha256=field.sha(field.canonical(recipe)), horizontal_reference='Authored local metric',
        vertical_reference='Authored zero plane', transform_sha256='0'*64,
        geometry_uncertainty='conditional_fixed_geometry')
    split = dict(policy='blocked-hash-3fold-sealed-1', block_origin_m=[-600., -600.],
                 block_size_m=[100., 100.], buffer_m=25., seed=104729)
    prior = dict(lower_kg_m3=[-1500.]*48, upper_kg_m3=[1500.]*48, start_kg_m3=[0.]*48,
        reference_kg_m3=[0.]*48, density_scale_kg_m3=1000., lengths_m=[80., 90., 70.],
        basis='Authored control', reference_in_smooth=True, spatial_weights='none')
    noise = dict(kind='full_covariance' if covariance else 'diagonal_sd', basis='measured_gaussian',
        citation='Authored numerical control, not measured evidence', cross_partition_dependence='declared_absent')
    details = dict(rights=dict(rights=source['rights']),
        geometry=dict(geometry_sha256=field.sha(geometry), horizontal_reference=source['horizontal_reference'],
            vertical_reference=source['vertical_reference'], surface_policy='Authored full active mesh',
            projection_error_assessment='Authored local Cartesian coordinates'),
        processing=dict(processing_kind=source['processing_kind'], quantity=source['quantity'],
            reference_description=source['reference_description'], normalization=recipe,
            corrections={key: dict(state='not_applicable', basis='Authored control') for key in field.CORRECTIONS}),
        uncertainty=noise | dict(original_unit='microGal', covariance_sha256=field.sha(cov) if cov else None),
        background=dict(geometry_sha256=field.sha(geometry), quantity='fixed_gz_up_mgal'),
        prior=dict(prior_sha256=field.sha(field.canonical(prior))),
        independence=dict(split_sha256=field.sha(field.canonical(split)), basis='declared_absent'))
    artifacts = {field.sha(b'Authored software evidence only'): b'Authored software evidence only'}
    records = {topic: field.canonical(dict(schema='gravity-m02-field-evidence-1', topic=topic,
        source_id=source['source_id'], raw_sha256=source['raw_sha256'], statement='Software control only',
        details=details[topic], attachments={role: next(iter(artifacts)) for role in field.ATTACHMENTS[topic]}))
        for topic in field.TOPICS}
    evidence = {topic: field.sha(raw) for topic, raw in records.items()}
    source.update(processing_sha256=evidence['processing'], transform_sha256=evidence['geometry'])
    metadata = dict(schema='gravity-m02-field-metadata-1', source=source,
        mesh=dict(origin_m=[-200., -200., -300.], hx_m=[100.]*4, hy_m=[100.]*4, hz_m=[100.]*3,
                  active=[True]*48), split=split, prior=prior, noise=noise, evidence=evidence)
    return field.canonical(metadata), geometry, records, artifacts, acquisition, cov


def test_sealed_compact_handoff_never_numeric_parses_outer():
    meta, geom, records, artifacts, acquisition, _ = control()
    initial = field.document(field.seal(meta, geom, records, artifacts))
    meta, geom, records, artifacts, acquisition, _ = control(poisoned=initial['outer_rows'] + initial['embargo_rows'])
    sealed = field.seal(meta, geom, records, artifacts)
    request, receipt = field.prepare(meta, geom, sealed, records, artifacts, acquisition)
    import gravity_l2 as l2
    l2._admit_calibration(request)
    assert request['observations']['rows'].tolist() == initial['development_rows']
    assert np.all(request['observations']['gz_up_mgal'] == -1.25)
    assert np.all(request['noise']['values'] == .02)
    assert field.document(receipt)['field_verified'] is False
    assert field.document(receipt)['outer_observations_numerically_parsed'] is False


def test_tampering_and_missing_evidence_rejected():
    meta, geom, records, artifacts, acquisition, _ = control()
    sealed = field.seal(meta, geom, records, artifacts)
    with pytest.raises(ValueError, match='geometry:'):
        field.prepare(meta, geom + b' ', sealed, records, artifacts, acquisition)
    with pytest.raises(ValueError, match='acquisition: bytes'):
        field.prepare(meta, geom, sealed, records, artifacts, acquisition + b' ')
    with pytest.raises(ValueError, match='evidence.processing'):
        field.seal(meta, geom, records | {'processing': b'{}'}, artifacts)
    with pytest.raises(ValueError, match='supporting bytes'):
        field.seal(meta, geom, records, {})


def test_covariance_scaling_and_cross_partition_rejection():
    meta, geom, records, artifacts, acquisition, cov = control(covariance=True)
    request, _ = field.prepare(meta, geom, field.seal(meta, geom, records, artifacts), records, artifacts, acquisition, cov)
    assert np.all(np.diag(request['noise']['values']) == 1e-6)
    split = field.document(field.seal(meta, geom, records, artifacts))
    meta, geom, records, artifacts, acquisition, cov = control(covariance=True,
        cross=(split['development_rows'][0], split['outer_rows'][0]))
    with pytest.raises(ValueError, match='cross-partition'):
        field.prepare(meta, geom, field.seal(meta, geom, records, artifacts), records, artifacts, acquisition, cov)


def test_cli_archive_reproduction(tmp_path, monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    import run_m02_field_intake as cli
    monkeypatch.setenv('GEOPHYSICS_LOCAL_DATA_ROOT', str(tmp_path))
    temp = tmp_path/'temp'
    temp.mkdir()
    monkeypatch.setenv('GEOPHYSICS_LOCAL_TEMP_ROOT', str(temp))
    meta, geom, records, artifacts, acquisition, _ = control()
    evidence = tmp_path/'evidence'
    evidence.mkdir()
    for raw in records.values():
        (evidence/(field.sha(raw)+'.json')).write_bytes(raw)
    for digest, raw in artifacts.items():
        (evidence/(digest+'.bin')).write_bytes(raw)
    for name, raw in [('meta.json', meta), ('geometry.csv', geom), ('acquisition.csv', acquisition)]:
        (tmp_path/name).write_bytes(raw)
    common = ['--metadata', str(tmp_path/'meta.json'), '--geometry', str(tmp_path/'geometry.csv'),
              '--evidence-dir', str(evidence)]
    assert cli.main(['seal', *common, '--output', str(tmp_path/'seal.json')]) == 0
    handoff = [*common, '--seal', str(tmp_path/'seal.json'), '--acquisition', str(tmp_path/'acquisition.csv'),
               '--receipt', str(tmp_path/'receipt.json'), '--archive', 'development.gza']
    assert cli.main(['prepare', *handoff]) == 0
    assert cli.main(['verify', *handoff]) == 0
    assert cli.main(['prepare', *handoff]) == 2

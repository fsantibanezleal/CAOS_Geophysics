"""Materialize only a previously committed physical job reservation.

The caller holds the writer and worker leases. No subprocess is started here.
Failures leave the reserved directory charged for reconciliation.
"""

from app.physical_contract import M, byte_sha, digest, require, uuid
from app.physical_forest import _row
from app.physical_publication import decode


def prepare_physical_stage(connection, files, *, owner_id, project_id, job_id, batch_id):
    for value in (owner_id, project_id, job_id, batch_id):
        uuid(value)
    from app.physical_roots import _ledger
    with _ledger(connection, caller_owned=True):
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?',
                   (job_id, owner_id, project_id))
        control = _row(connection, 'SELECT * FROM physical_job_controls WHERE job_id=?', (job_id,))
        batch = _row(connection, 'SELECT * FROM physical_custody_batches WHERE batch_id=?', (batch_id,))
        require(job['state'] == 'running' and not job['cancel_requested'] and
                (control['owner_id'], control['project_id'], control['stage_id'], control['request_sha256']) ==
                (owner_id, project_id, job_id, job['request_sha256']) and
                (batch['owner_id'], batch['project_id'], batch['origin_kind'], batch['origin_id'],
                 batch['stage_id'], batch['state']) == (owner_id, project_id, 'job_stage', job_id, job_id, 'reserved'),
                'physical_stage_reservation')
        rows = connection.execute('SELECT role,artifact_id,leaf,max_bytes,state FROM physical_custody_files '
                                  'WHERE batch_id=? ORDER BY ordinal', (batch_id,)).fetchall()
        require(len(rows) == 8 and all(row[4] == 'reserved' for row in rows), 'physical_stage_slots')
        slots = {row[0]: dict(artifact_id=row[1], leaf=row[2], cap=row[3]) for row in rows}
        require(set(slots) == {'input_spool','request_spool','scientific_output','completion','stdout_log',
                               'stderr_log','dataset_copy','result_copy'}, 'physical_stage_slots')
        parent = _row(connection, 'SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?',
                      (job['dataset_id'], owner_id, project_id))
        family = _row(connection, 'SELECT * FROM physical_dataset_families WHERE root_dataset_id=?',
                      (parent['root_dataset_id'],))
        require(family['state'] == 'published' and parent['version'] < family['next_ordinal'],
                'physical_stage_family')
        body = files.read(parent['storage_key'], cap=16*M, expected_bytes=parent['byte_count'],
                          expected_sha256=job['dataset_sha256'])
        request = control['request_bytes']
        require(digest(decode(request, 34*M)) == job['request_sha256'] and
                byte_sha(body) == control['dataset_sha256'], 'physical_stage_binding')
    stage = f'.job-staging/{job_id}'
    files.create_directory(stage)
    for role, data in (('input_spool', body), ('request_spool', request)):
        slot = slots[role]
        files.write_new(stage+'/'+slot['leaf'], data, cap=slot['cap'])
    return dict(stage=stage, request=decode(request, 34*M), input_bytes=body,
                child_dataset_id=slots['dataset_copy']['artifact_id'], slots=slots,
                proposed_version=family['next_ordinal'])


def complete_physical_stage(files, prepared, *, version, metrics, stdout, stderr):
    """Package after the supervisor has proved termination and bounded telemetry.

    This function does not itself establish process extinction or publish SQL.
    """
    from app.physical_compute import package_physical_outputs
    stage, slots = prepared['stage'], prepared['slots']
    for role, data in (('stdout_log', stdout), ('stderr_log', stderr)):
        slot = slots[role]
        require(type(data) is bytes and len(data) <= slot['cap'], 'physical_stage_log_limit')
    science = files.read(stage+'/'+slots['scientific_output']['leaf'], cap=slots['scientific_output']['cap'])
    completion = decode(files.read(stage+'/'+slots['completion']['leaf'], cap=4096), 4096)
    child, result = package_physical_outputs(request=prepared['request'], input_bytes=prepared['input_bytes'],
        child_dataset_id=prepared['child_dataset_id'], version=version, scientific_bytes=science,
        completion=completion, metrics=metrics)
    for role, data in (('stdout_log', stdout), ('stderr_log', stderr), ('dataset_copy', child), ('result_copy', result)):
        slot = slots[role]
        files.write_new(stage+'/'+slot['leaf'], data, cap=slot['cap'], allow_empty=role.endswith('_log'))
    files.verify_directory(stage, expected_files=[slot['leaf'] for slot in slots.values()])
    return [dict(kind=kind, artifact_id=slots[role]['artifact_id'],
                 storage_key=f"derived/{prepared['request']['owner_id']}/{prepared['request']['project_id']}/{lane}/{slots[role]['artifact_id']}.json",
                 bytes=len(data), sha256=byte_sha(data))
            for kind, role, lane, data in (('dataset','dataset_copy','datasets',child),
                                           ('result','result_copy','results',result))]

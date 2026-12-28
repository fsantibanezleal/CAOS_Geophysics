"""Read exact physical results only after auditing the entire producing chain."""
from app.physical_contract import CORRECTION, TRANSFORM, M, byte_sha, canonical, require, uuid
from app.physical_forest import _row
from app.physical_publication import audit_correction_ancestry, audit_transform_producer
from app.physical_roots import _ledger


def read_physical_result_transaction(connection, files, *, owner_id, project_id, job_id, approved_manifests):
    for value in (owner_id, project_id, job_id):
        uuid(value)
    with _ledger(connection, caller_owned=True):
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?',
                   (job_id, owner_id, project_id))
        require(job['state'] == 'succeeded' and job['method_id'] in (CORRECTION, TRANSFORM),
                'physical_result_not_ready')
        production = _row(connection, 'SELECT * FROM physical_dataset_productions WHERE job_id=?', (job_id,))
        child = _row(connection, 'SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?',
                     (production['child_dataset_id'], owner_id, project_id))
        if job['method_id'] == CORRECTION:
            _, snapshot = audit_correction_ancestry(connection, files, child, approved_manifests=approved_manifests)
            require(snapshot is not None and snapshot['job_id'] == job_id, 'physical_result_producer')
        else:
            audit_transform_producer(connection, files, child, approved_manifests=approved_manifests)
        key = f'derived/{owner_id}/{project_id}/results/{job_id}.json'
        require(job['result_key'] == key and production['result_sha256'] == job['result_sha256']
                and production['result_bytes'] == job['result_bytes'], 'physical_result_binding')
        return files.read(key, cap=64*M, expected_bytes=job['result_bytes'], expected_sha256=job['result_sha256'])


def read_physical_bundle_transaction(connection, files, *, owner_id, project_id, job_id, approved_manifests):
    """Return bounded original bytes, all verified in one caller-owned snapshot."""
    with _ledger(connection, caller_owned=True):
        result = read_physical_result_transaction(connection, files, owner_id=owner_id, project_id=project_id,
                                                  job_id=job_id, approved_manifests=approved_manifests)
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=?', (job_id,))
        production = _row(connection, 'SELECT * FROM physical_dataset_productions WHERE job_id=?', (job_id,))
        control = _row(connection, 'SELECT * FROM physical_job_controls WHERE job_id=?', (job_id,))
        child = _row(connection, 'SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?',
                     (production['child_dataset_id'], owner_id, project_id))
        parent = _row(connection, 'SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?',
                      (job['dataset_id'], owner_id, project_id))
        members = {'result.json': result, 'request.json': control['request_bytes']}
        for label, row, cap in (('input.json', parent, 16*M), ('dataset.json', child, 64*M)):
            members[label] = files.read(row['storage_key'], cap=cap, expected_bytes=row['byte_count'],
                                        expected_sha256=row['sha256'])
        members['manifest.json'] = canonical(dict(schema='geophysics.physical-export/v1', job_id=job_id,
            method_id=job['method_id'], members={k:dict(bytes=len(v), sha256=byte_sha(v)) for k,v in members.items()}))
        return members


def physical_bundle_response(members, job_id):
    import io
    import zipfile
    from fastapi.responses import Response
    uuid(job_id)
    require(set(members) == {'input.json','dataset.json','request.json','result.json','manifest.json'},
            'physical_bundle_members')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name, body in sorted(members.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            archive.writestr(info, body)
    return Response(output.getvalue(), media_type='application/zip', headers={
        'Cache-Control':'no-store', 'Content-Disposition':f'attachment; filename="physical-{job_id}.zip"'})


async def owned_physical_result(session, physical, job, *, bundle=False, lineage=False):
    from sqlalchemy import text
    from app.physical_assembly import PhysicalAssembly
    from app.physical_async_sql import run_native_transaction
    from app.errors import ApiError
    require(isinstance(physical, PhysicalAssembly) and session.info.get('physical_assembly') is physical,
            'physical_operator_assembly_required')
    physical.leases.require_held()
    require(not session.new and not session.dirty and not session.deleted, 'physical_read_pending_writer')
    owner, project, identifier = str(job.owner_id), job.project_id, job.id
    try:
        await session.rollback()
        await session.execute(text('BEGIN'))
        require(not (bundle and lineage), 'physical_read_operation')
        operation = ('read_lineage_members' if lineage else
                     'read_physical_bundle_transaction' if bundle else 'read_physical_result_transaction')
        body = await run_native_transaction(session, operation, files=physical.leases.files,
            owner_id=owner, project_id=project, job_id=identifier,
            approved_manifests=physical.participant.arguments()['approved_manifests'])
        physical.leases.require_held()
        return body
    except (ValueError, OSError) as error:
        raise ApiError(409, 'derived_integrity_failed', 'Physical result or its ancestry differs from its receipt') from error

"""Cancel an unclaimed physical job only after proving it has no stage files."""
from app.physical_contract import M, byte_sha, canonical, custody_file, custody_header, require, uuid, validate_custody
from app.physical_debt import ERRORS
from app.physical_forest import _row
from app.physical_roots import _ledger


def cancel_queued_physical_transaction(connection, files, *, owner_id, project_id, job_id, finished_at, finished_us):
    from app.physical_contract import CORRECTION, TRANSFORM, instant, integer
    for value in (owner_id, project_id, job_id):
        uuid(value)
    instant(finished_at, legacy=True)
    integer(finished_us)
    with _ledger(connection, caller_owned=True):
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?',
                   (job_id, owner_id, project_id))
        control = _row(connection, 'SELECT * FROM physical_job_controls WHERE job_id=?', (job_id,))
        batch = _row(connection, "SELECT * FROM physical_custody_batches WHERE stage_id=? AND origin_kind='job_stage'", (job_id,))
        require(job['state'] == 'queued' and job['method_id'] in (CORRECTION, TRANSFORM)
                and all(job[k] is None for k in ('started_at','worker_id','result_key','result_sha256','result_bytes'))
                and (control['owner_id'],control['project_id'],control['stage_id'],control['request_sha256']) ==
                (owner_id,project_id,job_id,job['request_sha256'])
                and (control['dataset_id'],control['dataset_sha256'],control['method_id']) ==
                (job['dataset_id'],job['dataset_sha256'],job['method_id'])
                and byte_sha(control['request_bytes']) == job['request_sha256']
                and (batch['owner_id'],batch['project_id'],batch['origin_id'],batch['method_id'],batch['state']) ==
                (owner_id,project_id,job_id,job['method_id'],'reserved')
                and tuple(batch[k] for k in ('raw_asset_id','raw_sha256','raw_bytes','stage_id','deletion_receipt_id')) ==
                tuple(control[k] for k in ('raw_asset_id','raw_sha256','raw_bytes','stage_id')) + (None,)
                and batch['inventory_bytes'] is None and batch['inventory_sha256'] is None
                and finished_us >= batch['created_us']
                and control['permanent_reservation_bytes'] == (80*M if job['method_id']==CORRECTION else 128*M)
                and batch['charged_bytes'] == batch['capacity_bytes']
                and not connection.execute('SELECT 1 FROM physical_publication_intents WHERE job_id=?',(job_id,)).fetchone()
                and not connection.execute('SELECT 1 FROM physical_dataset_productions WHERE job_id=?',(job_id,)).fetchone(),
                'physical_queued_cancel_state')
        header = {k:batch[k] for k in ('batch_id owner_id project_id origin_kind origin_id stage_id deletion_receipt_id '
                  'raw_asset_id raw_sha256 raw_bytes parser_version method_id capacity_bytes').split()}
        header['schema'] = 'geophysics.physical-custody/v1'
        custody_header(header)
        cursor = connection.execute('SELECT * FROM physical_custody_files WHERE batch_id=? ORDER BY ordinal',(batch['batch_id'],))
        columns = [c[0] for c in cursor.description]
        slots = [dict(zip(columns, row)) for row in cursor]
        for slot in slots:
            custody_file({k:v for k,v in slot.items() if k not in ('batch_id','state')}, header, measured=False)
        expected = [('input_spool','input.json'),('request_spool','request.json'),('scientific_output','scientific.json'),
                    ('completion','complete.json'),('stdout_log','stdout.txt'),('stderr_log','stderr.txt'),
                    ('dataset_copy','dataset.json'),('result_copy','result.json')]
        require(len(slots)==8 and [(r['role'],r['leaf']) for r in slots]==expected
                and [r['ordinal'] for r in slots] == list(range(1,9))
                and all(r['state']=='reserved' and r['location']=='stage' for r in slots)
                and slots[-1]['artifact_id']==job_id, 'physical_queued_cancel_slots')
        uuid(slots[-2]['artifact_id'])
        # A queued job has never acquired a stage. An unexpected path retains all debt.
        files.require_absent(f'.job-staging/{job_id}')
        inventory = dict(header, initial_files=[], removed_ordinals=[])
        require(validate_custody(inventory)['retained_bytes'] == 0, 'physical_queued_cancel_inventory')
        body = canonical(inventory)
        connection.execute('DELETE FROM physical_custody_files WHERE batch_id=?',(batch['batch_id'],))
        connection.execute("UPDATE physical_custody_batches SET state='removed',charged_bytes=0,inventory_bytes=?,"
                           'inventory_sha256=?,sealed_us=?,removed_us=? WHERE batch_id=?',
                           (body,byte_sha(body),finished_us,finished_us,batch['batch_id']))
        connection.execute('UPDATE physical_job_controls SET permanent_reservation_bytes=0 WHERE job_id=?',(job_id,))
        connection.execute("UPDATE processing_jobs SET state='cancelled',cancel_requested=1,finished_at=?,error_code=?,error_message=? WHERE id=?",
                           (finished_at,'physical_cancelled',ERRORS['physical_cancelled'],job_id))
        require(not connection.execute('PRAGMA foreign_key_check').fetchall(), 'physical_foreign_key_check')

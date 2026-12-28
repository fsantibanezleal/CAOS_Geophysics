"""Retire a drained M01 attempt without inventing scientific output or metrics."""

from app.physical_contract import (
    CORRECTION, TRANSFORM, M, byte_sha, canonical, custody_file, custody_header,
    instant, integer, require, uuid, validate_custody,
)
from app.physical_debt import ERRORS
from app.physical_forest import _row
from app.physical_roots import _ledger


def retire_incomplete_physical_transaction(connection, files, *, owner_id, project_id, job_id,
                                           batch_id, error_code, finished_at, finished_us):
    """Caller proves no child was started or that the bound child was reaped.

    Retain only literal files. Unknown inventory, changed spools, intents or
    uncertain termination leave the original reservation untouched.
    """
    for value in (owner_id, project_id, job_id, batch_id):
        uuid(value)
    instant(finished_at, legacy=True)
    integer(finished_us)
    require(error_code in ERRORS, 'physical_terminal_error')
    with _ledger(connection, caller_owned=True):
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?',
                   (job_id, owner_id, project_id))
        control = _row(connection, 'SELECT * FROM physical_job_controls WHERE job_id=?', (job_id,))
        batch = _row(connection, 'SELECT * FROM physical_custody_batches WHERE batch_id=?', (batch_id,))
        require(job['state'] == 'running' and job['method_id'] in (CORRECTION, TRANSFORM)
                and all(job[k] is None for k in ('result_key', 'result_sha256', 'result_bytes'))
                and (control['owner_id'], control['project_id'], control['dataset_id'], control['dataset_sha256'],
                     control['method_id'], control['request_sha256'], control['stage_id']) ==
                    (owner_id, project_id, job['dataset_id'], job['dataset_sha256'],
                     job['method_id'], job['request_sha256'], job_id)
                and byte_sha(control['request_bytes']) == job['request_sha256']
                and control['permanent_reservation_bytes'] == (80*M if job['method_id'] == CORRECTION else 128*M)
                and (batch['owner_id'], batch['project_id'], batch['origin_kind'], batch['origin_id'],
                     batch['stage_id'], batch['method_id'], batch['state']) ==
                    (owner_id, project_id, 'job_stage', job_id, job_id, job['method_id'], 'reserved')
                and tuple(batch[k] for k in ('raw_asset_id','raw_sha256','raw_bytes')) ==
                    tuple(control[k] for k in ('raw_asset_id','raw_sha256','raw_bytes'))
                and batch['inventory_bytes'] is None and batch['inventory_sha256'] is None
                and batch['charged_bytes'] == batch['capacity_bytes'] and finished_us >= batch['created_us']
                and not connection.execute('SELECT 1 FROM physical_publication_intents WHERE job_id=?', (job_id,)).fetchone()
                and not connection.execute('SELECT 1 FROM physical_dataset_productions WHERE job_id=?', (job_id,)).fetchone(),
                'physical_incomplete_state')
        require(error_code != 'physical_cancelled' or job['cancel_requested'], 'physical_cancel_not_requested')
        if job['cancel_requested']:
            error_code = 'physical_cancelled'
        header = {k: batch[k] for k in ('batch_id owner_id project_id origin_kind origin_id stage_id '
            'deletion_receipt_id raw_asset_id raw_sha256 raw_bytes parser_version method_id capacity_bytes').split()}
        header['schema'] = 'geophysics.physical-custody/v1'
        custody_header(header)
        cursor = connection.execute('SELECT * FROM physical_custody_files WHERE batch_id=? ORDER BY ordinal', (batch_id,))
        names = [column[0] for column in cursor.description]
        slots = [dict(zip(names, row)) for row in cursor]
        expected = [('input_spool','input.json'), ('request_spool','request.json'),
                    ('scientific_output','scientific.json'), ('completion','complete.json'),
                    ('stdout_log','stdout.txt'), ('stderr_log','stderr.txt'),
                    ('dataset_copy','dataset.json'), ('result_copy','result.json')]
        require(len(slots) == 8 and [(s['role'], s['leaf']) for s in slots] == expected
                and [s['ordinal'] for s in slots] == list(range(1, 9))
                and all(s['state'] == 'reserved' and s['location'] == 'stage' for s in slots)
                and slots[-1]['artifact_id'] == job_id, 'physical_incomplete_slots')
        uuid(slots[-2]['artifact_id'])
        for slot in slots:
            custody_file({k:v for k,v in slot.items() if k not in ('state', 'batch_id')}, header, measured=False)
        stage = '.job-staging/'+job_id
        try:
            leaves = files.names(stage, limit=9)
            exists = True
        except FileNotFoundError:
            files.require_absent(stage)
            leaves = []
            exists = False
        require(len(leaves) == len(set(leaves)) and set(leaves) <= {s['leaf'] for s in slots},
                'physical_incomplete_inventory')
        if exists:
            files.verify_directory(stage, expected_files=leaves)
        entries = []
        for slot in slots:
            if slot['leaf'] not in leaves:
                continue
            body = files.read(stage+'/'+slot['leaf'], cap=slot['max_bytes'])
            if slot['role'] == 'input_spool':
                require(byte_sha(body) == control['dataset_sha256'], 'physical_incomplete_spool')
            if slot['role'] == 'request_spool':
                require(body == control['request_bytes'], 'physical_incomplete_spool')
            entry = {k:v for k,v in slot.items() if k not in ('state', 'batch_id')}
            entry.update(actual_bytes=len(body), actual_sha256=byte_sha(body))
            entries.append(entry)
        if exists:
            files.verify_directory(stage, expected_files=leaves)
        else:
            files.require_absent(stage)
        inventory = dict(header, initial_files=entries, removed_ordinals=[])
        charge = validate_custody(inventory)['retained_bytes']
        body = canonical(inventory)
        present = {entry['ordinal'] for entry in entries}
        for slot in slots:
            if slot['ordinal'] not in present:
                connection.execute('DELETE FROM physical_custody_files WHERE batch_id=? AND ordinal=?',
                                   (batch_id, slot['ordinal']))
        for entry in entries:
            connection.execute("UPDATE physical_custody_files SET state='present',actual_bytes=?,actual_sha256=? "
                               'WHERE batch_id=? AND ordinal=?',
                               (entry['actual_bytes'], entry['actual_sha256'], batch_id, entry['ordinal']))
        connection.execute('UPDATE physical_custody_batches SET state=?,charged_bytes=?,inventory_bytes=?,'
                           'inventory_sha256=?,sealed_us=?,removed_us=? WHERE batch_id=?',
                           ('cleanup_pending' if entries else 'removed', charge, body, byte_sha(body),
                            finished_us, None if entries else finished_us, batch_id))
        state = 'cancelled' if error_code == 'physical_cancelled' else 'failed'
        connection.execute('UPDATE processing_jobs SET state=?,finished_at=?,wall_ms=NULL,physical_cpu_ms=NULL,'
                           'peak_rss_bytes=NULL,scratch_bytes=NULL,error_code=?,error_message=? WHERE id=?',
                           (state, finished_at, error_code, ERRORS[error_code], job_id))
        connection.execute('UPDATE physical_job_controls SET permanent_reservation_bytes=0 WHERE job_id=?', (job_id,))
        require(not connection.execute('PRAGMA foreign_key_check').fetchall(), 'physical_foreign_key_check')

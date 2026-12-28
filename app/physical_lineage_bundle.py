"""Portable physical lineage, bound to the audited owner-scoped SQL snapshot.

The archive contains derived envelopes and producer requests/results, never the
original raw asset. Hash consistency does not authenticate an offline sender.
"""
from __future__ import annotations

import io
import zipfile

from app.physical_contract import CORRECTION, TRANSFORM, M, byte_sha, canonical, decode_source, digest, integer, require, sha, uuid
from app.physical_forest import _row
from app.physical_wire import scientific_digest

SCHEMA = 'geophysics.physical-lineage-export/v1'
MAX_BYTES = 128 * M
MAX_NODES = 5


def _name(kind, index):
    return f'{kind}/{index:04d}.json'


def _decode(body):
    try:
        value = decode_source([body], max_bytes=64*M)
        require(type(value) is dict and canonical(value) == body, 'lineage_canonical')
        return value
    except (ValueError, UnicodeError, RecursionError) as error:
        raise ValueError('lineage_json') from error


def verify_lineage_members(members):
    """Verify byte, identity and producer edges without a scientific refit."""
    require(type(members) is dict and 'manifest.json' in members and
            all(type(v) is bytes for v in members.values()) and sum(map(len, members.values())) <= MAX_BYTES,
            'lineage_size')
    manifest = _decode(members['manifest.json'])
    require(set(manifest) == {'schema','owner_id','project_id','raw_asset_id','raw_sha256','raw_bytes',
            'selected_dataset_id','nodes','edges','members','raw_bytes_included'} and manifest['schema'] == SCHEMA
            and manifest['raw_bytes_included'] is False, 'lineage_manifest')
    for key in ('owner_id','project_id','raw_asset_id','selected_dataset_id'):
        uuid(manifest[key])
    nodes, edges = manifest['nodes'], manifest['edges']
    require(type(nodes) is list and 2 <= len(nodes) <= MAX_NODES and type(edges) is list
            and len(edges) == len(nodes)-1, 'lineage_depth')
    expected = {_name('datasets', i) for i in range(len(nodes))}
    expected.update(_name(kind, i) for i in range(1, len(nodes)) for kind in ('requests','results'))
    require(set(members) == expected | {'manifest.json'} and type(manifest['members']) is dict
            and set(manifest['members']) == expected, 'lineage_members')
    for name in expected:
        body = members[name]
        require(manifest['members'][name] == {'bytes':len(body), 'sha256':byte_sha(body)}, 'lineage_hash')
    family = {k:manifest[k] for k in ('owner_id','project_id','raw_asset_id','raw_sha256','raw_bytes')}
    sha(manifest['raw_sha256'])
    integer(manifest['raw_bytes'], 1, 16*M)
    previous = previous_body = previous_edge = previous_result = previous_request = None
    seen = set()
    for index, node in enumerate(nodes):
        body = members[_name('datasets', index)]
        dataset = _decode(body)
        uuid(dataset['dataset_id'])
        integer(dataset['version'], 1)
        require(type(node) is dict and set(node) == {'dataset_id','version','sha256','bytes'} and
                node == dict(dataset_id=dataset['dataset_id'], version=dataset['version'], sha256=byte_sha(body), bytes=len(body))
                and dataset['schema'] == 'geophysics.physical-dataset/v2' and
                all(dataset[k] == v for k,v in family.items()) and dataset['dataset_id'] not in seen and
                scientific_digest(dataset['payload']) == dataset['scientific_payload_sha256'], 'lineage_dataset')
        seen.add(dataset['dataset_id'])
        if index == 0:
            require(dataset['kind'] == 'root' and dataset['version'] == 1 and dataset['parent_dataset_id'] is None
                    and dataset['parent_dataset_sha256'] is None and dataset['root_dataset_id'] == dataset['dataset_id'],
                    'lineage_root')
        else:
            edge = edges[index-1]
            req = _decode(members[_name('requests', index)])
            result = _decode(members[_name('results', index)])
            require(type(edge) is dict and set(edge) == {'parent_dataset_id','child_dataset_id','job_id','method_id'}
                    and edge == dict(parent_dataset_id=previous['dataset_id'], child_dataset_id=dataset['dataset_id'],
                                     job_id=req['job_id'], method_id=req['method_id']) and req['method_id'] in (CORRECTION,TRANSFORM)
                    and dataset['kind'] == 'derived' and dataset['version'] > previous['version']
                    and dataset['parent_dataset_id'] == previous['dataset_id']
                    and dataset['parent_dataset_sha256'] == byte_sha(previous_body)
                    and dataset['root_dataset_id'] == nodes[0]['dataset_id']
                    and dataset['source'] == previous['source'], 'lineage_edge')
            require(req['schema'] == 'geophysics.physical-request/v2' and result['schema'] == 'geophysics.physical-result/v2'
                    and req['dataset_id'] == result['dataset_id'] == previous['dataset_id']
                    and req['dataset_sha256'] == result['dataset_sha256'] == byte_sha(previous_body)
                    and req['root_dataset_id'] == nodes[0]['dataset_id']
                    and all(req[k] == result[k] == v for k,v in family.items())
                    and req['job_id'] == result['job_id'] and req['method_id'] == result['method_id']
                    and digest(req) == result['request_sha256']
                    and digest(req['parameters']) == req['submitted_parameters_sha256'] == result['submitted_parameters_sha256']
                    and digest(req['module_manifest']) == req['module_manifest_sha256'] == result['module_manifest_sha256']
                    and req['module_manifest'] == result['module_manifest']
                    and scientific_digest(req['scientific_request']) == req['scientific_request_sha256'] == result['scientific_request_sha256']
                    and scientific_digest(result['scientific_result']) == result['scientific_result_sha256']
                    and result['output_dataset_id'] == dataset['dataset_id'] and result['output_dataset_sha256'] == byte_sha(body)
                    and canonical(result['scientific_result'], scientific=True) == canonical(dataset['payload'], scientific=True)
                    and dataset['production']['job_id'] == req['job_id']
                    and dataset['production']['request_sha256'] == digest(req)
                    and dataset['production']['method_id'] == req['method_id']
                    and dataset['production']['scientific_result_sha256'] == result['scientific_result_sha256']
                    and dataset['production']['module_manifest_sha256'] == result['module_manifest_sha256']
                    and dataset['production']['scientific_verdict'] == result['scientific_verdict'], 'lineage_producer')
            uuid(req['job_id'])
            science = req['scientific_request']
            if req['method_id'] == CORRECTION:
                expected_input = (previous['payload'] if previous['kind'] == 'root'
                                  else previous['payload']['correction_result']['dataset'])
                require(science['schema_version'] == 'gravity-station-adapter-request-1'
                        and science['method'] == CORRECTION
                        and canonical(science['dataset'], scientific=True) == canonical(expected_input, scientific=True)
                        and science['input_dataset_sha256'] == scientific_digest(expected_input)
                        and canonical(science['config'], scientific=True) == canonical(req['parameters'], scientific=True)
                        and science['submitted_config_sha256'] == scientific_digest(science['config']),
                        'lineage_scientific_input')
            else:
                require(previous['kind'] == 'derived' and previous_edge is not None
                        and previous_edge['method_id'] == CORRECTION
                        and science['schema_version'] == 'gravity-transform-request-1'
                        and canonical(science['correction_result'], scientific=True) ==
                            canonical(previous['payload']['correction_result'], scientific=True)
                        and all(canonical(science[k], scientific=True) == canonical(req['parameters'][k], scientific=True)
                                for k in ('geometry', 'config')), 'lineage_scientific_input')
            require(index == len(nodes)-1 or (req['method_id'] == CORRECTION and result['scientific_verdict'] == 'passed'),
                    'lineage_terminal_transform')
            snapshot = req['parent_production']
            if previous_edge is None:
                require(snapshot is None, 'lineage_root_production')
            else:
                require(type(snapshot) is dict and snapshot['output_dataset_id'] == previous['dataset_id']
                        and snapshot['output_dataset_sha256'] == byte_sha(previous_body)
                        and snapshot['output_dataset_bytes'] == len(previous_body)
                        and snapshot['output_dataset_version'] == previous['version']
                        and snapshot['job_id'] == previous_edge['job_id']
                        and snapshot['method_id'] == previous_edge['method_id']
                        and snapshot['request_sha256'] == digest(previous_request)
                        and snapshot['result_sha256'] == digest(previous_result)
                        and snapshot['result_bytes'] == len(canonical(previous_result)), 'lineage_prior_production')
            previous_edge = edge
            previous_request, previous_result = req, result
        previous, previous_body = dataset, body
    require(previous['dataset_id'] == manifest['selected_dataset_id'], 'lineage_selected')
    return manifest


def read_lineage_members(connection, files, *, owner_id, project_id, job_id, approved_manifests):
    """Audit the complete chain first, then collect exact bytes in the same snapshot."""
    from app.physical_result_read import read_physical_result_transaction
    from app.physical_roots import _ledger

    with _ledger(connection, caller_owned=True):
        read_physical_result_transaction(connection, files, owner_id=owner_id, project_id=project_id,
                                         job_id=job_id, approved_manifests=approved_manifests)
        job = _row(connection, 'SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?',
                   (job_id, owner_id, project_id))
        production = _row(connection, 'SELECT * FROM physical_dataset_productions WHERE job_id=?', (job_id,))
        current = production['child_dataset_id']
        rows, seen = [], set()
        while current is not None:
            require(current not in seen and len(rows) < MAX_NODES, 'lineage_depth')
            seen.add(current)
            row = _row(connection, 'SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?',
                       (current, owner_id, project_id))
            rows.append(row)
            current = row['parent_dataset_id']
        rows.reverse()
        require(rows[0]['kind'] == 'root' and rows[-2]['id'] == job['dataset_id'], 'lineage_selected_job')
        members, nodes, edges, total = {}, [], [], 0

        def add(name, body):
            nonlocal total
            total += len(body)
            require(total <= MAX_BYTES - M, 'lineage_size')  # reserve bounded manifest space
            members[name] = body

        for index, row in enumerate(rows):
            cap = 64*M if row['payload_schema'] == 'gravity-transform-result-1' else 16*M
            body = files.read(row['storage_key'], cap=cap, expected_bytes=row['byte_count'], expected_sha256=row['sha256'])
            add(_name('datasets', index), body)
            nodes.append(dict(dataset_id=row['id'], version=row['version'], sha256=row['sha256'], bytes=len(body)))
            if index:
                prod = _row(connection, 'SELECT * FROM physical_dataset_productions WHERE child_dataset_id=?', (row['id'],))
                control = _row(connection, 'SELECT * FROM physical_job_controls WHERE job_id=?', (prod['job_id'],))
                producer = _row(connection, 'SELECT * FROM processing_jobs WHERE id=?', (prod['job_id'],))
                require(control['request_sha256'] == byte_sha(control['request_bytes']) and
                        producer['result_sha256'] == prod['result_sha256'], 'lineage_control')
                add(_name('requests', index), control['request_bytes'])
                add(_name('results', index), files.read(producer['result_key'], cap=64*M,
                    expected_bytes=producer['result_bytes'], expected_sha256=producer['result_sha256']))
                edges.append(dict(parent_dataset_id=rows[index-1]['id'], child_dataset_id=row['id'],
                                  job_id=prod['job_id'], method_id=prod['method_id']))
        root = rows[0]
        manifest = dict(schema=SCHEMA, owner_id=owner_id, project_id=project_id, raw_asset_id=root['raw_asset_id'],
            raw_sha256=root['raw_sha256'], raw_bytes=_decode(members[_name('datasets', 0)])['raw_bytes'],
            selected_dataset_id=rows[-1]['id'], nodes=nodes, edges=edges, raw_bytes_included=False,
            members={k:dict(bytes=len(v), sha256=byte_sha(v)) for k,v in members.items()})
        members['manifest.json'] = canonical(manifest)
        verify_lineage_members(members)
        return members


def lineage_zip(members):
    verify_lineage_members(members)
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        for name in sorted(members):
            archive.writestr(zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0)), members[name])
    return output.getvalue()


def verify_lineage_zip(encoded):
    """Re-import an uncompressed bounded archive, checking all producer edges."""
    require(type(encoded) is bytes and len(encoded) <= MAX_BYTES + 65536, 'lineage_archive_size')
    try:
        with zipfile.ZipFile(io.BytesIO(encoded)) as archive:
            infos = archive.infolist()
            require(1 <= len(infos) <= 1 + MAX_NODES + 2*(MAX_NODES-1) and
                    len({i.filename for i in infos}) == len(infos) and
                    all(i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1 for i in infos) and
                    sum(i.file_size for i in infos) <= MAX_BYTES, 'lineage_archive')
            allowed = {'manifest.json'} | {_name('datasets', i) for i in range(MAX_NODES)} | {
                _name(kind, i) for i in range(1, MAX_NODES) for kind in ('requests','results')}
            require(all(i.filename in allowed for i in infos), 'lineage_archive_member')
            members = {i.filename:archive.read(i) for i in infos}
    except (zipfile.BadZipFile, RuntimeError) as error:
        raise ValueError('lineage_archive') from error
    try:
        return verify_lineage_members(members), members
    except (KeyError, TypeError, IndexError, OverflowError) as error:
        raise ValueError('lineage_structure') from error

"""Durable physical job admission, before any stage file or scientific process.

The caller owns the writer lease, the verified runtime admission and the WAL
transaction. This operation never starts a worker or installs files.
"""
from app.physical_compute import build_physical_request
from app.physical_contract import CORRECTION, TRANSFORM, M, byte_sha, canonical, digest, integer, require, uuid, validate_custody
from app.physical_forest import _row
from app.physical_roots import _ledger


def reserve_physical_job_transaction(connection, files, *, owner_id, project_id, dataset_id,
        job_id, batch_id, method_id, parameters, approved_manifest, approved_manifests,
        admission_receipt_sha256, quota_bytes, created_us, created_at, profile_records,
        approved_installations):
    """Reserve a bounded job and its complete stage inventory in one transaction.

    A matching active/successful fingerprint is returned without a new charge.
    Admission receipt and manifest must be selected by the trusted runtime,
    never accepted from a client.
    """
    from app.physical_accounting import account_private_charge
    from app.physical_publication import audit_correction_ancestry
    from app.physical_contract import instant
    for value in (owner_id, project_id, dataset_id, job_id, batch_id):
        uuid(value)
    integer(created_us)
    integer(quota_bytes, 1, 1024*M)
    instant(created_at, legacy=True)
    require(method_id in (CORRECTION, TRANSFORM), "physical_intake_method")
    require(approved_manifests.get(digest(approved_manifest)) == approved_manifest, "physical_intake_manifest")
    with _ledger(connection, caller_owned=True):
        parent = _row(connection, "SELECT * FROM observation_datasets WHERE id=? AND owner_id=? AND project_id=?",
                      (dataset_id, owner_id, project_id))
        body, prior = audit_correction_ancestry(connection, files, parent, approved_manifests=approved_manifests)
        from app.physical_publication import decode
        envelope = decode(body, 16*M)
        request = build_physical_request(job_id=job_id, input_bytes=body, parameters=parameters,
            method_id=method_id, parent_production=prior, approved_manifest=approved_manifest,
            admission_receipt_sha256=admission_receipt_sha256)
        fingerprint = digest(dict(schema="geophysics.physical-job-fingerprint/v1",
            dataset_sha256=byte_sha(body), method_id=method_id, parameters=parameters,
            module_manifest_sha256=digest(approved_manifest), admission_receipt_sha256=admission_receipt_sha256))
        existing = connection.execute("SELECT id FROM processing_jobs WHERE owner_id=? AND project_id=? AND dataset_id=? "
            "AND dataset_sha256=? AND method_id=? AND physical_fingerprint=? AND state IN ('queued','running','succeeded')",
            (owner_id, project_id, dataset_id, byte_sha(body), method_id, fingerprint)).fetchone()
        if existing:
            return dict(job_id=existing[0], reused=True)
        capacity, permanent = (256*M, 80*M) if method_id == CORRECTION else (512*M, 128*M)
        charge = account_private_charge(connection, owner_id, profile_records=profile_records,
                                        approved_installations=approved_installations)["total"]
        request_bytes, manifest_bytes = canonical(request), canonical(approved_manifest)
        prior_bytes = None if prior is None else canonical(prior)
        require(len(request_bytes) <= 34*M and len(manifest_bytes) <= 65536 and
                (prior_bytes is None or len(prior_bytes) <= M), "physical_intake_request_limit")
        # request_json is another retained literal copy, and preflight is bounded.
        preflight = canonical(dict(schema="geophysics.physical-preflight/v1",
            admission_receipt_sha256=admission_receipt_sha256, stage_bytes=capacity,
            permanent_bytes=permanent, fingerprint=fingerprint))
        require(charge + capacity + permanent + 2*len(request_bytes) + len(manifest_bytes) +
                len(prior_bytes or b"") + len(preflight) <= quota_bytes, "physical_account_quota")
        connection.execute("INSERT INTO processing_jobs(id,project_id,owner_id,dataset_id,dataset_sha256,method_id,"
            "request_json,request_sha256,preflight,state,cancel_requested,created_at,physical_fingerprint) "
            "VALUES(?,?,?,?,?,?,?,?,?,'queued',0,?,?)",
            (job_id, project_id, owner_id, dataset_id, byte_sha(body), method_id, request_bytes.decode(),
             digest(request), preflight.decode(), created_at, fingerprint))
        control = dict(job_id=job_id, owner_id=owner_id, project_id=project_id, dataset_id=dataset_id,
            dataset_sha256=byte_sha(body), root_dataset_id=parent["root_dataset_id"], raw_asset_id=parent["raw_asset_id"],
            raw_sha256=envelope["raw_sha256"], raw_bytes=envelope["raw_bytes"], method_id=method_id,
            request_sha256=digest(request), request_bytes=request_bytes,
            submitted_parameters_sha256=request["submitted_parameters_sha256"],
            scientific_request_sha256=request["scientific_request_sha256"], module_manifest_bytes=manifest_bytes,
            module_manifest_sha256=digest(approved_manifest), parent_production_bytes=prior_bytes,
            stage_id=job_id, permanent_reservation_bytes=permanent,
            admission_receipt_sha256=admission_receipt_sha256, created_us=created_us)
        connection.execute(f"INSERT INTO physical_job_controls({','.join(control)}) VALUES({','.join('?' for _ in control)})",
                           tuple(control.values()))
        batch = dict(batch_id=batch_id, owner_id=owner_id, project_id=project_id, origin_kind="job_stage",
            origin_id=job_id, stage_id=job_id, deletion_receipt_id=None, raw_asset_id=parent["raw_asset_id"],
            raw_sha256=envelope["raw_sha256"], raw_bytes=envelope["raw_bytes"], parser_version="gravity-stations-json/v1",
            method_id=method_id, capacity_bytes=capacity, state="reserved", charged_bytes=capacity,
            inventory_bytes=None, inventory_sha256=None, created_us=created_us, sealed_us=None, removed_us=None)
        connection.execute(f"INSERT INTO physical_custody_batches({','.join(batch)}) VALUES({','.join('?' for _ in batch)})",
                           tuple(batch.values()))
        # Child identity is allocated at publication, so its slot is bound here.
        from uuid import uuid4
        child_id = str(uuid4())
        slots = (("input_spool", None, "input.json", 16*M), ("request_spool", None, "request.json", 34*M),
                 ("scientific_output", None, "scientific.json", 64*M if method_id == TRANSFORM else 16*M),
                 ("completion", None, "complete.json", 4096), ("stdout_log", None, "stdout.txt", 65536),
                 ("stderr_log", None, "stderr.txt", 65536), ("dataset_copy", child_id, "dataset.json", 64*M if method_id == TRANSFORM else 16*M),
                 ("result_copy", job_id, "result.json", 64*M))
        for ordinal, (role, artifact, leaf, cap) in enumerate(slots, 1):
            connection.execute("INSERT INTO physical_custody_files(batch_id,ordinal,role,location,artifact_id,leaf,max_bytes,state) "
                "VALUES(?,?,?,'stage',?,?,?,'reserved')", (batch_id, ordinal, role, artifact, leaf, cap))
        return dict(job_id=job_id, reused=False, child_dataset_id=child_id, request=request, input_bytes=body)


def seal_physical_job_transaction(connection, files, *, owner_id, project_id, job_id, batch_id, sealed_us):
    """Seal the complete measured stage after the supervisor has proved extinction.

    The caller retains the worker exclusion and native termination evidence.
    This operation never infers process death or publishes scientific output.
    """
    from app.physical_publication import decode
    from app.physical_contract import custody_file
    for value in (owner_id, project_id, job_id, batch_id):
        uuid(value)
    integer(sealed_us)
    with _ledger(connection, caller_owned=True):
        job = _row(connection, "SELECT * FROM processing_jobs WHERE id=? AND owner_id=? AND project_id=?",
                   (job_id, owner_id, project_id))
        control = _row(connection, "SELECT * FROM physical_job_controls WHERE job_id=?", (job_id,))
        batch = _row(connection, "SELECT * FROM physical_custody_batches WHERE batch_id=?", (batch_id,))
        require(job["state"] == "running" and control["stage_id"] == job_id and
                (batch["owner_id"], batch["project_id"], batch["origin_kind"], batch["origin_id"], batch["stage_id"],
                 batch["method_id"], batch["state"]) ==
                (owner_id, project_id, "job_stage", job_id, job_id, job["method_id"], "reserved") and
                sealed_us >= batch["created_us"], "physical_job_seal_identity")
        cursor = connection.execute("SELECT * FROM physical_custody_files WHERE batch_id=? ORDER BY ordinal", (batch_id,))
        names = [c[0] for c in cursor.description]
        slots = [dict(zip(names, row)) for row in cursor]
        require(len(slots) == 8 and all(s["state"] == "reserved" for s in slots), "physical_job_seal_slots")
        entries = [{k:v for k,v in slot.items() if k not in ("state", "batch_id")} for slot in slots]
        header = {k:batch[k] for k in ("batch_id owner_id project_id origin_kind origin_id stage_id deletion_receipt_id "
            "raw_asset_id raw_sha256 raw_bytes parser_version method_id capacity_bytes").split()}
        header["schema"] = "geophysics.physical-custody/v1"
        stage = f".job-staging/{job_id}"
        files.verify_directory(stage, expected_files=[s["leaf"] for s in entries])
        bodies = {}
        for slot in entries:
            custody_file(slot, header, measured=False)
            body = files.read(stage+"/"+slot["leaf"], cap=slot["max_bytes"])
            bodies[slot["role"]] = body
            slot.update(actual_bytes=len(body), actual_sha256=byte_sha(body))
        require(byte_sha(bodies["input_spool"]) == control["dataset_sha256"] and
                bodies["request_spool"] == control["request_bytes"], "physical_job_seal_spool")
        child, result = decode(bodies["dataset_copy"], 64*M), decode(bodies["result_copy"], 64*M)
        completion = decode(bodies["completion"], 4096)
        science = decode(bodies["scientific_output"], 64*M)
        from app.physical_contract import fields
        fields(completion, "schema job_id method_id scientific_request_sha256 scientific_result_sha256 output_bytes output_sha256 scientific_verdict")
        require(completion["schema"] == "geophysics.physical-child-completion/v1" and
                completion["scientific_verdict"] in ("passed", "non_pass") and
                (job["method_id"] != CORRECTION or completion["scientific_verdict"] == "passed"),
                "physical_job_seal_completion")
        require(child["dataset_id"] == next(s["artifact_id"] for s in entries if s["role"] == "dataset_copy")
                and result["job_id"] == job_id and result["output_dataset_sha256"] == byte_sha(bodies["dataset_copy"])
                and canonical(child["payload"], scientific=True) == bodies["scientific_output"]
                and canonical(result["scientific_result"], scientific=True) == bodies["scientific_output"]
                and completion["output_sha256"] == byte_sha(bodies["scientific_output"])
                and completion["output_bytes"] == len(bodies["scientific_output"])
                and completion["scientific_request_sha256"] == control["scientific_request_sha256"]
                and completion["scientific_result_sha256"] == digest(science, scientific=True)
                and completion["job_id"] == job_id and completion["method_id"] == job["method_id"],
                "physical_job_seal_output")
        inventory = dict(header, initial_files=entries, removed_ordinals=[])
        charge = validate_custody(inventory)["retained_bytes"]
        encoded = canonical(inventory)
        for slot in entries:
            connection.execute("UPDATE physical_custody_files SET actual_bytes=?,actual_sha256=?,state='present' "
                "WHERE batch_id=? AND ordinal=?", (slot["actual_bytes"], slot["actual_sha256"], batch_id, slot["ordinal"]))
        connection.execute("UPDATE physical_custody_batches SET state='sealed',charged_bytes=?,inventory_bytes=?,"
            "inventory_sha256=?,sealed_us=? WHERE batch_id=?", (charge, encoded, byte_sha(encoded), sealed_us, batch_id))
        return inventory

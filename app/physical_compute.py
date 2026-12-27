"""Construct source-bound scientific requests from already audited physical inputs.

This pure boundary grants no runtime or host admission. The caller must obtain
the parent bytes, manifest and admission receipt from their respective
independently verified authorities, and persist the resulting request unchanged.
"""

from copy import deepcopy
import re

from app.physical_contract import CORRECTION, TRANSFORM, M, byte_sha, canonical, digest, fields, integer, require, sha, uuid
from app.physical_producer import PARENT_KEYS, _configuration, _manifest
from app.physical_wire import DATASET_KEYS, STATES, root_envelope, scientific_digest


def build_physical_request(*, job_id, input_bytes, parameters, method_id, parent_production,
                           approved_manifest, admission_receipt_sha256):
    """Bind one correction or terminal transform to the exact audited parent."""
    uuid(job_id)
    sha(admission_receipt_sha256)
    require(method_id in (CORRECTION, TRANSFORM), "physical_request_method")
    require(type(input_bytes) is bytes and 0 < len(input_bytes) <= 16*M, "physical_request_parent_bytes")
    from app.physical_publication import decode
    parent = decode(input_bytes, 16*M)
    fields(parent, DATASET_KEYS)
    if parent["kind"] == "root":
        parent = root_envelope([input_bytes])
        require(parent_production is None and method_id == CORRECTION, "physical_request_root")
        dataset = parent["payload"]
    else:
        from app.physical_producer import _child
        parent = _child(input_bytes)
        require(type(parent_production) is dict, "physical_request_parent_production")
        fields(parent_production, PARENT_KEYS)
        require(parent_production["method_id"] == CORRECTION and parent_production["state"] == "succeeded"
                and parent_production["scientific_verdict"] == "passed"
                and (parent_production["output_dataset_id"], parent_production["output_dataset_sha256"],
                     parent_production["output_dataset_bytes"]) ==
                    (parent["dataset_id"], byte_sha(input_bytes), len(input_bytes)),
                "physical_request_parent_production")
        for key in ("owner_id", "project_id", "root_dataset_id", "raw_asset_id", "raw_sha256", "raw_bytes"):
            require(parent_production[key] == parent[key], "physical_request_parent_family")
        for key in ("job_id", "method_id", "request_sha256", "adapter_result_sha256", "module_manifest_sha256", "scientific_verdict"):
            require(parent_production[key] == parent["production"][key], "physical_request_parent_production")
        require(parent_production["adapter_result_sha256"] == parent["scientific_payload_sha256"],
                "physical_request_parent_production")
        dataset = parent["payload"]["correction_result"]["dataset"]
    require(type(parameters) is dict, "physical_request_parameters")
    manifest = deepcopy(approved_manifest)
    if method_id == CORRECTION:
        _manifest(manifest, approved_manifest)
        _configuration(parameters, [s["station_id"] for s in dataset["stations"]])
        require(STATES.index(parameters['target']) > STATES.index(dataset['state']),
                'physical_request_correction_order')
        science = dict(schema_version="gravity-station-adapter-request-1", method=CORRECTION,
                       dataset=deepcopy(dataset), config=deepcopy(parameters),
                       input_dataset_sha256=scientific_digest(dataset),
                       submitted_config_sha256=scientific_digest(parameters))
        limits = dict(cpu_ms=60000, wall_seconds=120, rss_bytes=768*M, scratch_bytes=256*M)
    else:
        from app.physical_transform_producer import PINS_TRANSFORM
        require(parent["kind"] == "derived" and parent["payload_schema"] == "gravity-station-adapter-result-1",
                "physical_request_transform_parent")
        fields(parameters, "geometry config")
        from app.physical_transform_producer import _geometry_config
        _geometry_config(dict(geometry=parameters['geometry'], config=parameters['config']), parent)
        fields(manifest, "schema parser_sha256 wrapper_sha256 adapter_sha256 core_sha256 transform_sha256 runtime_manifest")
        require(manifest["schema"] == "geophysics.physical-modules/v1" and manifest["adapter_sha256"] is None
                and manifest["runtime_manifest"]["packages"] == PINS_TRANSFORM, "physical_request_manifest")
        runtime = manifest["runtime_manifest"]
        fields(runtime, "python python_implementation packages")
        require(runtime["python_implementation"] == "CPython" and type(runtime["python"]) is str
                and re.fullmatch(r"3\.12\.\d+", runtime["python"]), "physical_request_manifest")
        for key in ("parser_sha256", "wrapper_sha256", "core_sha256", "transform_sha256"):
            sha(manifest[key])
        science = dict(schema_version="gravity-transform-request-1",
                       correction_result=deepcopy(parent["payload"]["correction_result"]),
                       geometry=deepcopy(parameters["geometry"]), config=deepcopy(parameters["config"]))
        limits = dict(cpu_ms=240000, wall_seconds=300, rss_bytes=1536*M, scratch_bytes=512*M)
    limits.update(scientific_input_bytes=16*M, child_output_bytes=64*M, stdout_bytes=65536, stderr_bytes=65536)
    require(len(canonical(science, scientific=True)) <= 16*M and len(canonical(parameters)) <= 16*M,
            "physical_request_size")
    return dict(schema="geophysics.physical-request/v2", job_id=job_id,
                **{key: parent[key] for key in ("owner_id", "project_id", "root_dataset_id",
                                                "raw_asset_id", "raw_sha256", "raw_bytes")},
                dataset_id=parent["dataset_id"], dataset_sha256=byte_sha(input_bytes),
                method_id=method_id, parameters=deepcopy(parameters),
                submitted_parameters_sha256=digest(parameters), scientific_request=science,
                scientific_request_sha256=scientific_digest(science),
                parent_production=deepcopy(parent_production), module_manifest=manifest,
                module_manifest_sha256=digest(manifest), limits=limits,
                admission_receipt_sha256=admission_receipt_sha256)


def package_physical_outputs(*, request, input_bytes, child_dataset_id, version, scientific_bytes,
                             completion, metrics):
    """Package a completed child for publication. Metrics must come from the supervisor.

    This function does not measure resources, install files, or commit SQL. The
    publication transaction independently audits the resulting complete bytes.
    """
    fields(request, "schema job_id owner_id project_id dataset_id dataset_sha256 root_dataset_id raw_asset_id raw_sha256 raw_bytes method_id parameters submitted_parameters_sha256 scientific_request scientific_request_sha256 parent_production module_manifest module_manifest_sha256 limits admission_receipt_sha256")
    require(request["schema"] == "geophysics.physical-request/v2" and
            request["method_id"] in (CORRECTION, TRANSFORM), "physical_package_request")
    for key in ("job_id", "owner_id", "project_id", "dataset_id", "root_dataset_id", "raw_asset_id"):
        uuid(request[key])
    uuid(child_dataset_id)
    require(child_dataset_id not in (request["dataset_id"], request["root_dataset_id"], request["job_id"]),
            "physical_package_identity")
    require(type(input_bytes) is bytes and byte_sha(input_bytes) == request["dataset_sha256"],
            "physical_package_input")
    from app.physical_publication import decode
    parent = decode(input_bytes, 16*M)
    integer(version, parent["version"]+1)
    for key in ("owner_id", "project_id", "root_dataset_id", "raw_asset_id", "raw_sha256", "raw_bytes"):
        require(parent[key] == request[key], "physical_package_family")
    require(parent["dataset_id"] == request["dataset_id"] and
            digest(request["parameters"]) == request["submitted_parameters_sha256"] and
            scientific_digest(request["scientific_request"]) == request["scientific_request_sha256"] and
            digest(request["module_manifest"]) == request["module_manifest_sha256"], "physical_package_binding")
    method = request["method_id"]
    cap = 16*M if method == CORRECTION else 64*M
    require(type(scientific_bytes) is bytes and 0 < len(scientific_bytes) <= cap, "physical_package_output")
    science = decode(scientific_bytes, cap)
    require(canonical(science, scientific=True) == scientific_bytes, "physical_package_scientific_encoding")
    verdict = "passed" if method == CORRECTION or science["selection"]["status"] == "passed" else "non_pass"
    fields(completion, "schema job_id method_id scientific_request_sha256 scientific_result_sha256 output_bytes output_sha256 scientific_verdict")
    require(completion == dict(schema="geophysics.physical-child-completion/v1", job_id=request["job_id"],
            method_id=method, scientific_request_sha256=request["scientific_request_sha256"],
            scientific_result_sha256=scientific_digest(science), output_bytes=len(scientific_bytes),
            output_sha256=byte_sha(scientific_bytes), scientific_verdict=verdict), "physical_package_completion")
    fields(metrics, "wall_ms cpu_ms peak_rss_bytes scratch_peak_bytes")
    limits = request["limits"]
    for key, ceiling in (("wall_ms", limits["wall_seconds"]*1000), ("cpu_ms", limits["cpu_ms"]),
                         ("peak_rss_bytes", limits["rss_bytes"]), ("scratch_peak_bytes", limits["scratch_bytes"])):
        integer(metrics[key], 1 if key == "peak_rss_bytes" else 0, ceiling)
    manifest = request["module_manifest"]
    runtime = manifest["runtime_manifest"]
    receipt = dict(metrics, child_output_bytes=len(scientific_bytes), environment=runtime,
                   environment_sha256=digest(runtime), admission_receipt_sha256=request["admission_receipt_sha256"])
    production = dict(job_id=request["job_id"], method_id=method, request_sha256=digest(request),
                      adapter_result_sha256=scientific_digest(science) if method == CORRECTION else None,
                      scientific_result_sha256=scientific_digest(science),
                      module_manifest_sha256=request["module_manifest_sha256"], scientific_verdict=verdict)
    child = dict(schema="geophysics.physical-dataset/v2", dataset_id=child_dataset_id, version=version,
                 **{k: request[k] for k in ("owner_id", "project_id", "raw_asset_id", "raw_sha256", "raw_bytes", "root_dataset_id")},
                 parent_dataset_id=request["dataset_id"], parent_dataset_sha256=request["dataset_sha256"],
                 parser_version="gravity-stations-json/v1", kind="derived",
                 modality="gravity_physical_station" if method == CORRECTION else "gravity_equivalent_source_transform",
                 payload_schema="gravity-station-adapter-result-1" if method == CORRECTION else "gravity-transform-result-1",
                 scientific_payload_sha256=scientific_digest(science), payload=science, source=parent["source"],
                 production=production, structural_verdict="child_verified")
    child_bytes = canonical(child)
    require(len(child_bytes) <= cap, "physical_package_dataset_limit")
    result = dict(schema="geophysics.physical-result/v2",
                  **{k: request[k] for k in ("job_id", "owner_id", "project_id", "dataset_id", "dataset_sha256",
                      "raw_asset_id", "raw_sha256", "raw_bytes", "method_id", "submitted_parameters_sha256",
                      "scientific_request_sha256", "module_manifest", "module_manifest_sha256")},
                  output_dataset_id=child_dataset_id, output_dataset_sha256=byte_sha(child_bytes),
                  request_sha256=digest(request), scientific_result_sha256=scientific_digest(science),
                  scientific_verdict=verdict, scientific_result=science, receipt=receipt)
    result_bytes = canonical(result)
    require(len(result_bytes) <= 64*M, "physical_package_result_limit")
    return child_bytes, result_bytes

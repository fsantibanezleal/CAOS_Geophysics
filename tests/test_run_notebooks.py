"""Focused regression tests for deterministic notebook output handling."""
from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from scripts.run_notebooks import (
    canonical_png,
    discover,
    notebook_scratch_path,
    output_differences,
    same_bytes,
    staged_notebook_source,
    strip_volatile,
    within_declared_plot_tolerance,
)


POLICY = {
    "kind": "png-pixel-drift",
    "max_changed_pixel_fraction": 0.01,
    "max_normalized_mean_absolute_error": 0.01,
}


def test_discover_accepts_multiple_notebook_paths_and_deduplicates() -> None:
    english = "notebooks/en/03-magnetics/01-magnetic-quantities-and-frame.ipynb"
    spanish = "notebooks/es/03-magnetics/01-magnetic-quantities-and-frame.ipynb"

    assert discover([english, spanish, english]) == [
        (Path(__file__).resolve().parents[1] / english).resolve(),
        (Path(__file__).resolve().parents[1] / spanish).resolve(),
    ]


def test_notebook_scratch_isolated_between_language_mirrors() -> None:
    root = Path("external-temp")
    english = notebook_scratch_path(root, "notebooks/en/08-learning/05-m12-velocity-checkpoint.ipynb")
    spanish = notebook_scratch_path(root, "notebooks/es/08-learning/05-m12-velocity-checkpoint.ipynb")
    assert english != spanish
    assert english.is_relative_to(root) and spanish.is_relative_to(root)


def test_notebook_staleness_report_names_generated_cell_ids(tmp_path: Path) -> None:
    fresh = tmp_path / "fresh.ipynb"
    committed = tmp_path / "committed.ipynb"
    fresh.write_text(json.dumps({"cells": [{"cell_type": "code", "id": "generated-id", "outputs": []}]}),
                     encoding="utf-8")
    committed.write_text(json.dumps({"cells": [{"cell_type": "code", "outputs": []}]}), encoding="utf-8")

    assert output_differences(fresh, committed) == "cell IDs differ at 0"


def test_notebook_normalization_canonicalizes_string_and_list_sources() -> None:
    from_list = strip_volatile({"cells": [{"cell_type": "markdown", "source": ["A\n", "B"]}]})
    from_string = strip_volatile({"cells": [{"cell_type": "markdown", "source": "A\nB"}]})

    assert from_list == from_string


def test_notebook_comparison_ignores_volatile_python_version_metadata(tmp_path: Path) -> None:
    fresh = tmp_path / "fresh.ipynb"
    committed = tmp_path / "committed.ipynb"
    cells = [{"cell_type": "markdown", "source": ["Lesson"], "metadata": {}}]
    fresh.write_text(json.dumps({"cells": cells, "metadata": {"language_info": {"name": "python"}}}),
                     encoding="utf-8")
    committed.write_text(json.dumps({"cells": cells, "metadata": {
        "language_info": {"name": "python", "version": "3.12.10", "file_extension": ".py"}
    }}), encoding="utf-8")

    assert same_bytes(fresh, committed)


def test_notebook_comparison_still_detects_changed_outputs(tmp_path: Path) -> None:
    fresh = tmp_path / "fresh.ipynb"
    committed = tmp_path / "committed.ipynb"
    for path, value in ((fresh, "new"), (committed, "old")):
        path.write_text(json.dumps({"cells": [{"cell_type": "code", "source": [], "metadata": {},
                                               "outputs": [{"output_type": "stream", "text": value}]}]}),
                        encoding="utf-8")

    assert not same_bytes(fresh, committed)


def test_check_workspace_stages_released_models_with_notebooks(tmp_path: Path) -> None:
    source = tmp_path / "product"
    model = source / "models" / "picker" / "weights.json"
    manuscript = source / "manuscripts" / "analysis" / "simulator.py"
    notebook = source / "notebooks" / "en" / "06-seismology" / "04-learned-picker.ipynb"
    model.parent.mkdir(parents=True)
    manuscript.parent.mkdir(parents=True)
    notebook.parent.mkdir(parents=True)
    model.write_text('{"weights": [1, 2, 3]}', encoding="utf-8")
    manuscript.write_text("VALUE = 7\n", encoding="utf-8")
    notebook.write_text("{}", encoding="utf-8")
    (source / "VERSION").write_text("0.04.003\n", encoding="utf-8")
    experiment_output = source / "data" / "experiments" / "discardable-run" / "large-result.bin"
    experiment_output.parent.mkdir(parents=True)
    experiment_output.write_bytes(b"generated run output")
    support = source / "tests" / "data" / "magnetic_survey_support.py"
    fixture = source / "tests" / "fixtures" / "magnetic_survey" / "generate.py"
    support.parent.mkdir(parents=True)
    fixture.parent.mkdir(parents=True)
    support.write_text("SUPPORT = True\n", encoding="utf-8")
    fixture.write_text("FIXTURE = True\n", encoding="utf-8")

    staged = staged_notebook_source(tmp_path / "check", notebook.relative_to(source).as_posix(), source)

    assert staged.is_file()
    repo = staged.parents[3]
    assert (repo / "models" / "picker" / "weights.json").read_bytes() == model.read_bytes()
    assert (repo / "manuscripts" / "analysis" / "simulator.py").read_bytes() == manuscript.read_bytes()
    assert (repo / "VERSION").read_text(encoding="utf-8") == "0.04.003\n"
    assert not (repo / "data" / "experiments").exists()
    assert (repo / "tests" / "data" / "magnetic_survey_support.py").read_bytes() == support.read_bytes()
    assert (repo / "tests" / "fixtures" / "magnetic_survey" / "generate.py").read_bytes() == fixture.read_bytes()


def test_m13_notebook_materializes_only_verified_compressed_onnx_in_scratch(tmp_path: Path) -> None:
    source = tmp_path / "product"
    assets = source / "data/derived/phase/browser-assets/stead"
    notebook = source / "notebooks/en/06-seismology/04-m13-learned-phase-picking.ipynb"
    assets.mkdir(parents=True)
    notebook.parent.mkdir(parents=True)
    notebook.write_text("{}\n", encoding="utf-8")
    model_bytes = b"frozen onnx bytes"
    (assets / "model.onnx.gz").write_bytes(gzip.compress(model_bytes))
    (assets / "manifest.json").write_text(json.dumps({"model": {
        "file": "model.onnx", "bytes": len(model_bytes),
        "sha256": hashlib.sha256(model_bytes).hexdigest(),
    }}), encoding="utf-8")

    staged = staged_notebook_source(
        tmp_path / "check", notebook.relative_to(source).as_posix(), source
    )
    staged_model = staged.parents[3] / "data/derived/phase/browser-assets/stead/model.onnx"

    assert staged_model.read_bytes() == model_bytes
    assert not (assets / "model.onnx").exists()


def test_m13_notebook_rejects_corrupt_compressed_onnx(tmp_path: Path) -> None:
    source = tmp_path / "product"
    assets = source / "data/derived/phase/browser-assets/stead"
    notebook = source / "notebooks/en/06-seismology/04-m13-learned-phase-picking.ipynb"
    assets.mkdir(parents=True)
    notebook.parent.mkdir(parents=True)
    notebook.write_text("{}\n", encoding="utf-8")
    model_bytes = b"wrong model"
    (assets / "model.onnx.gz").write_bytes(gzip.compress(model_bytes))
    (assets / "manifest.json").write_text(json.dumps({"model": {
        "file": "model.onnx", "bytes": len(model_bytes), "sha256": "0" * 64,
    }}), encoding="utf-8")

    import pytest

    with pytest.raises(ValueError, match="do not match the frozen manifest"):
        staged_notebook_source(
            tmp_path / "check", notebook.relative_to(source).as_posix(), source
        )


def test_long_valley_check_stages_only_its_declared_inputs(tmp_path: Path) -> None:
    source = tmp_path / "product"
    notebook = source / "notebooks" / "en" / "02-gravity" / "03-long-valley-time-lapse-processing.ipynb"
    pipeline = source / "data-pipeline" / "long_valley_timelapse.py"
    artifact = source / "data" / "derived" / "field" / "long-valley" / "1982-06_to_1999-07.json"
    unrelated = source / "models" / "large-checkpoint.bin"
    notebook.parent.mkdir(parents=True)
    pipeline.parent.mkdir(parents=True)
    artifact.parent.mkdir(parents=True)
    unrelated.parent.mkdir(parents=True)
    notebook.write_text("{}", encoding="utf-8")
    pipeline.write_text("PIPELINE = True\n", encoding="utf-8")
    artifact.write_text("{}\n", encoding="utf-8")
    unrelated.write_bytes(b"unrelated model")

    staged = staged_notebook_source(tmp_path / "check", notebook.relative_to(source).as_posix(), source)
    repo = staged.parents[3]

    assert staged.is_file()
    assert (repo / "data-pipeline" / "long_valley_timelapse.py").read_bytes() == pipeline.read_bytes()
    assert (repo / artifact.relative_to(source)).read_bytes() == artifact.read_bytes()
    assert not (repo / "models").exists()
    assert not (repo / "docs").exists()
    assert not (repo / "data" / "derived" / "v2").exists()


def test_selective_check_completes_a_tree_after_a_narrow_notebook_was_staged(tmp_path: Path) -> None:
    source = tmp_path / "product"
    field = source / "notebooks" / "en" / "02-gravity" / "03-long-valley-time-lapse-processing.ipynb"
    general = source / "notebooks" / "en" / "03-magnetics" / "01-magnetic-quantities-and-frame.ipynb"
    sibling = source / "notebooks" / "es" / "03-magnetics" / "01-magnetic-quantities-and-frame.ipynb"
    pipeline = source / "data-pipeline" / "long_valley_timelapse.py"
    for path in (field, general, sibling, pipeline):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n", encoding="utf-8")

    complete_trees: set[str] = set()
    check_root = tmp_path / "check"
    staged_notebook_source(check_root, field.relative_to(source).as_posix(), source, complete_trees)
    staged = staged_notebook_source(
        check_root, general.relative_to(source).as_posix(), source, complete_trees
    )

    assert staged.is_file()
    repo = staged.parents[3]
    assert (repo / sibling.relative_to(source)).is_file()


def test_m11_check_stages_receipt_and_pipeline_without_full_data_tree(tmp_path: Path) -> None:
    source = tmp_path / "product"
    notebook = source / "notebooks" / "en" / "07-joint" / "04-m11-physical-matrix-evidence.ipynb"
    pipeline = source / "data-pipeline" / "joint_survey_cases.py"
    receipt = (
        source
        / "docs"
        / "design"
        / "features"
        / "joint-survey-inversion"
        / "evidence"
        / "m11-final-precision-20261025.json"
    )
    unrelated = source / "data" / "derived" / "v2" / "large-case.npy"
    notebook.parent.mkdir(parents=True)
    pipeline.parent.mkdir(parents=True)
    receipt.parent.mkdir(parents=True)
    unrelated.parent.mkdir(parents=True)
    notebook.write_text("{}", encoding="utf-8")
    pipeline.write_text("PIPELINE = True\n", encoding="utf-8")
    receipt.write_text("{}\n", encoding="utf-8")
    unrelated.write_bytes(b"unrelated large case")

    staged = staged_notebook_source(tmp_path / "check", notebook.relative_to(source).as_posix(), source)
    repo = staged.parents[3]

    assert staged.is_file()
    assert (repo / pipeline.relative_to(source)).read_bytes() == pipeline.read_bytes()
    assert (repo / receipt.relative_to(source)).read_bytes() == receipt.read_bytes()
    assert not (repo / "data").exists()
    assert not (repo / "docs" / "design" / "SDD.md").exists()


def test_m12_checkpoint_and_nullspace_lessons_stage_only_their_inputs(tmp_path: Path) -> None:
    source = tmp_path / "product"
    pipeline_module = source / "data-pipeline" / "velocity_validation.py"
    checkpoint_dir = source / "models" / "experimental" / "m12-velocity-cpu-20260928"
    checkpoint_receipt = checkpoint_dir / "receipt.json"
    checkpoint_weights = checkpoint_dir / "m12-velocity.npz"
    mimir_receipt = source / "docs" / "validation" / "mimir-source-reproduction-2026-12-13.json"
    mimir_paired = source / "docs" / "validation" / "mimir-heldout-paired-2026-12-13.json"
    mimir_paired_md = source / "docs" / "validation" / "mimir-heldout-paired-2026-12-13.md"
    mimir_audit = source / "docs" / "research" / "m12-mimir-tgv2-source-audit-2026-11-06.md"
    nullspace_receipt = source / "data" / "derived" / "v2" / "models" / "m12-nullspace-v1_1" / "receipt.json"
    unrelated = source / "data" / "derived" / "v2" / "FWI_LAYERED" / "reference.json"
    pipeline_module.parent.mkdir(parents=True)
    checkpoint_dir.mkdir(parents=True)
    mimir_receipt.parent.mkdir(parents=True)
    mimir_audit.parent.mkdir(parents=True)
    nullspace_receipt.parent.mkdir(parents=True)
    unrelated.parent.mkdir(parents=True)
    pipeline_module.write_text("PIPELINE = True\n", encoding="utf-8")
    checkpoint_receipt.write_text("{\"receipt\": true}\n", encoding="utf-8")
    checkpoint_weights.write_bytes(b"frozen weights")
    mimir_receipt.write_text("{\"runs\": 15}\n", encoding="utf-8")
    mimir_paired.write_text("{\"paired\": true}\n", encoding="utf-8")
    mimir_paired_md.write_text("Paired MIMIR metrics.\n", encoding="utf-8")
    mimir_audit.write_text("Pinned MIMIR audit.\n", encoding="utf-8")
    nullspace_receipt.write_text("{}\n", encoding="utf-8")
    unrelated.write_bytes(b"unrelated case")

    checkpoint = source / "notebooks" / "en" / "08-learning" / "05-m12-velocity-checkpoint.ipynb"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_text("{}", encoding="utf-8")
    staged_checkpoint = staged_notebook_source(
        tmp_path / "checkpoint-check", checkpoint.relative_to(source).as_posix(), source
    )
    checkpoint_repo = staged_checkpoint.parents[3]
    assert (checkpoint_repo / pipeline_module.relative_to(source)).is_file()
    assert (checkpoint_repo / checkpoint_receipt.relative_to(source)).read_bytes() == checkpoint_receipt.read_bytes()
    assert (checkpoint_repo / checkpoint_weights.relative_to(source)).read_bytes() == checkpoint_weights.read_bytes()
    assert (checkpoint_repo / mimir_receipt.relative_to(source)).read_bytes() == mimir_receipt.read_bytes()
    assert (checkpoint_repo / mimir_paired.relative_to(source)).read_bytes() == mimir_paired.read_bytes()
    assert (checkpoint_repo / mimir_paired_md.relative_to(source)).read_bytes() == mimir_paired_md.read_bytes()
    assert (checkpoint_repo / mimir_audit.relative_to(source)).read_bytes() == mimir_audit.read_bytes()
    assert not (checkpoint_repo / "data").exists()

    nullspace = source / "notebooks" / "es" / "08-learning" / "06-nullspace-refinement-evidence.ipynb"
    nullspace.parent.mkdir(parents=True)
    nullspace.write_text("{}", encoding="utf-8")
    staged_nullspace = staged_notebook_source(
        tmp_path / "nullspace-check", nullspace.relative_to(source).as_posix(), source
    )
    nullspace_repo = staged_nullspace.parents[3]
    assert (nullspace_repo / pipeline_module.relative_to(source)).is_file()
    assert (nullspace_repo / nullspace_receipt.relative_to(source)).read_bytes() == nullspace_receipt.read_bytes()
    assert not (nullspace_repo / unrelated.relative_to(source)).exists()


def test_m10_check_stages_catalog_and_only_reference_case_files(tmp_path: Path) -> None:
    source = tmp_path / "product"
    notebook = source / "notebooks" / "en" / "06-seismology" / "05-m10-fwi-case-matrix.ipynb"
    notebook.parent.mkdir(parents=True)
    notebook.write_text("{}", encoding="utf-8")
    (source / "data-pipeline").mkdir(parents=True)
    (source / "data-pipeline" / "fwi_lesson.py").write_text("PIPELINE = True\n", encoding="utf-8")
    v2 = source / "data" / "derived" / "v2"
    v2.mkdir(parents=True)
    (v2 / "catalog.json").write_text("{}\n", encoding="utf-8")
    case_ids = ("FWI_LAYERED", "FWI_FAULT", "FWI_CYCLE_SKIP", "FWI_NOISY")
    for case_id in case_ids:
        case_dir = v2 / case_id
        case_dir.mkdir()
        (case_dir / "reference.json").write_text("{}\n", encoding="utf-8")
        (case_dir / "contrast.json").write_text("unneeded", encoding="utf-8")

    staged = staged_notebook_source(tmp_path / "check", notebook.relative_to(source).as_posix(), source)
    repo = staged.parents[3]

    assert (repo / "data" / "derived" / "v2" / "catalog.json").is_file()
    for case_id in case_ids:
        assert (repo / "data" / "derived" / "v2" / case_id / "reference.json").is_file()
        assert not (repo / "data" / "derived" / "v2" / case_id / "contrast.json").exists()
    assert not (repo / "data" / "derived" / "v2" / "models").exists()


def encoded_png(image: Image.Image, *, compression: int) -> str:
    stream = io.BytesIO()
    image.save(stream, format="PNG", compress_level=compression)
    return base64.b64encode(stream.getvalue()).decode("ascii")


def write_notebook(path: Path, image: Image.Image, *, label: str = "same", policy: dict | None = POLICY) -> None:
    output = {
        "output_type": "display_data",
        "data": {"image/png": encoded_png(image, compression=1), "text/plain": [label]},
        "metadata": {},
    }
    metadata = {"caos": {}}
    if policy is not None:
        metadata["caos"]["render_tolerance"] = policy
    notebook = {
        "metadata": metadata,
        "cells": [{"cell_type": "code", "source": ["display(image)"], "outputs": [output]}],
    }
    path.write_text(json.dumps(notebook), encoding="utf-8")


def test_canonical_png_is_idempotent_and_pixel_preserving():
    pixels = np.zeros((12, 16, 4), dtype=np.uint8)
    pixels[:, :, :] = [17, 83, 149, 255]
    pixels[2:7, 4:10] = [201, 52, 91, 255]
    image = Image.fromarray(pixels, mode="RGBA")
    encoded = encoded_png(image, compression=1)

    canonical = canonical_png(encoded)
    canonical_again = canonical_png(canonical)

    assert canonical_again == canonical
    with Image.open(io.BytesIO(base64.b64decode(canonical))) as decoded:
        assert decoded.mode == "RGBA"
        assert decoded.size == image.size
        assert decoded.tobytes() == image.tobytes()


def test_declared_tolerance_accepts_only_small_pixel_drift(tmp_path: Path):
    original = Image.new("RGBA", (32, 32), (30, 80, 120, 255))
    changed = original.copy()
    changed.putpixel((4, 7), (31, 81, 121, 255))
    left, right = tmp_path / "fresh.ipynb", tmp_path / "saved.ipynb"
    write_notebook(left, changed)
    write_notebook(right, original)

    assert within_declared_plot_tolerance(left, right)


def test_declared_tolerance_rejects_large_plot_changes(tmp_path: Path):
    original = Image.new("RGBA", (32, 32), (30, 80, 120, 255))
    changed = original.copy()
    for x in range(12):
        for y in range(12):
            changed.putpixel((x, y), (230, 20, 30, 255))
    left, right = tmp_path / "fresh.ipynb", tmp_path / "saved.ipynb"
    write_notebook(left, changed)
    write_notebook(right, original)

    assert not within_declared_plot_tolerance(left, right)


def test_declared_tolerance_does_not_hide_non_image_output_changes(tmp_path: Path):
    image = Image.new("RGBA", (8, 8), (20, 40, 60, 255))
    left, right = tmp_path / "fresh.ipynb", tmp_path / "saved.ipynb"
    write_notebook(left, image, label="fresh metric")
    write_notebook(right, image, label="saved metric")

    assert not within_declared_plot_tolerance(left, right)


def test_plot_tolerance_is_opt_in(tmp_path: Path):
    image = Image.new("RGBA", (8, 8), (20, 40, 60, 255))
    left, right = tmp_path / "fresh.ipynb", tmp_path / "saved.ipynb"
    write_notebook(left, image, policy=None)
    write_notebook(right, image, policy=None)
    fresh = json.loads(left.read_text(encoding="utf-8"))
    fresh["cells"][0]["outputs"][0]["data"]["image/png"] = encoded_png(
        Image.new("RGBA", (8, 8), (21, 40, 60, 255)), compression=1
    )
    left.write_text(json.dumps(fresh), encoding="utf-8")

    assert not within_declared_plot_tolerance(left, right)

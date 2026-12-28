#!/usr/bin/env python3
"""Run the product notebooks (CAOS_MANAGE ``conventions/product-notebooks.md`` section 7, template 0.10.000).

Executes each ``notebooks/<language>/<topic>/<notebook>.ipynb`` top to bottom in a fresh kernel (``nbclient``), with the
notebook's own folder as the working directory and a timeout per notebook, then strips the volatile metadata and writes the
notebook in place: the only writer of a notebook's outputs, so execution counts run 1, 2, 3 with no gap. Consecutive stream
outputs of one name are coalesced into one (as nbconvert does), so the committed bytes do not depend on kernel flush timing.

    python scripts/run_notebooks.py                 # every notebook, in place
    python scripts/run_notebooks.py --only notebooks/en/01-getting-started/01-first-run.ipynb
    python scripts/run_notebooks.py --only notebooks/en/01-getting-started/01-first-run.ipynb --only notebooks/es/01-getting-started/01-first-run.ipynb
    python scripts/run_notebooks.py --check --tmp DIR   # executes in-memory notebook copies, saves outputs under DIR, fails on errors
                                                        # or committed bytes that differ from a fresh run (stale outputs)
    python scripts/run_notebooks.py --check --keep-results --tmp DIR  # also retains fresh notebooks for review
    CAOS_TEMP_ROOT=DIR python scripts/run_notebooks.py --check      # the same, the temp root from the environment

``--check`` executes each saved notebook in memory against the repository's read-only scientific inputs and writes the fresh
notebook result under a unique folder in the temp root the caller names (``--tmp DIR``, else ``CAOS_TEMP_ROOT``; the device's
    temp root, never a path written in the repository). It removes that folder after the run unless ``--keep-results`` is
    specified, and excludes the ignored ``data/experiments`` run-output tree from staging. Notebook-generated files must use ``CAOS_TEMP_ROOT``. Without a
temp root it stops with exit 2, and the system temp folder is never used. A product that declares method packages (``product.json``
``method_packages``, PyPI distributions) must have them installed here, each with an exact pin in ``notebooks/requirements.txt``,
and no notebook may define a name they define: the run stops before any notebook executes (``scripts/check_notebooks.py`` holds
the same names statically when the packages are installed).

It runs in the notebook runtime declared by ``scripts/local/workflow.json`` (``when: notebooks``), created by
``scripts/setup.sh --notebooks`` or ``scripts/setup.ps1 -Notebooks`` from ``notebooks/requirements.txt``.
External environments use the same configured ``CAOS_VENVS_ROOT`` and product namespace as setup; no local alias is required.
Started with another interpreter, it re-runs itself in that environment. A local release gate, never CI
(ADR-0074). A missing artifact fails the notebook with its path in the error; nothing stands in for it.
A notebook outside ``notebooks/<language>/<topic>/<notebook>.ipynb`` fails the run before any notebook executes.
Exit 0 every notebook ran, 1 on any failure, 2 on a usage or environment problem.
"""
from __future__ import annotations

import argparse
import base64
import copy
import gzip
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = ROOT / "notebooks"
VENV = ROOT / ".venv-notebooks"
# the time one notebook may take, seconds (the example's longest runs in well under a minute)
TIMEOUT_SECONDS = 600
KERNEL = "python3"
KERNELSPEC = {"display_name": "Python 3", "language": "python", "name": "python3"}
KEEP_NOTEBOOK_METADATA = ("kernelspec", "language_info", "caos")
LANGS = ("en", "es")
LAYOUT = "notebooks/<language>/<topic>/<notebook>.ipynb"


def notebook_environment() -> Path:
    """Use the same declared external runtime as setup, without creating an alias."""
    config_path = ROOT / "scripts/local/workflow.json"
    if not config_path.is_file():
        return VENV
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not config.get("external_environments_required"):
        return VENV
    candidates = [item["path"] for item in config.get("environments", []) if item.get("when") == "notebooks"]
    if len(candidates) != 1:
        raise ValueError("Declare exactly one notebook runtime in scripts/local/workflow.json")
    helper_path = ROOT / "scripts/local/workflow.py"
    if not helper_path.is_file():
        raise ValueError("The external notebook runtime requires scripts/local/workflow.py")
    spec = importlib.util.spec_from_file_location("notebook_local_workflow", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    try:
        return helper.environment_directory(ROOT, candidates[0])
    except helper.Failure as error:
        raise ValueError(str(error)) from error


def venv_python(directory: Path | None = None) -> Path | None:
    directory = notebook_environment() if directory is None else directory
    for rel in ("Scripts/python.exe", "bin/python"):
        if (directory / rel).is_file():
            return directory / rel
    return None


def coalesce_streams(outputs: list[dict]) -> list[dict]:
    """Consecutive ``stream`` outputs of one name joined into one: nbclient keeps each iopub message as its own output, so
    the split would follow the kernel's flush timing and rewrite a committed notebook from run to run."""
    merged: list[dict] = []
    for out in outputs:
        last = merged[-1] if merged else {}
        if out.get("output_type") == "stream" and last.get("output_type") == "stream" and last.get("name") == out.get("name"):
            merged[-1]["text"] = "".join(merged[-1]["text"]) + "".join(out["text"])
        else:
            merged.append(dict(out))
    for out in merged:
        if out.get("output_type") == "stream":
            out["text"] = "".join(out["text"]).splitlines(keepends=True)  # nbformat's own shape: a list of lines
    return merged


def canonical_png(encoded: str) -> str:
    """Normalize PNG container bytes while preserving the exact rendered pixels."""
    from PIL import Image, PngImagePlugin

    with Image.open(io.BytesIO(base64.b64decode(encoded))) as source:
        source.load()
        metadata = PngImagePlugin.PngInfo()
        software = source.info.get("Software")
        if software:
            metadata.add_text("Software", software)
        output = io.BytesIO()
        source.save(output, format="PNG", pnginfo=metadata, dpi=source.info.get("dpi"),
                    optimize=False, compress_level=9)
    return base64.b64encode(output.getvalue()).decode("ascii")


def strip_volatile(nb: dict) -> dict:
    """The notebook without what changes from run to run or machine to machine: timings, widget state, the kernel's Python
    version and every cell metadata key but ``tags``, with consecutive streams coalesced. Cell ids stay (nbformat 4.5)."""
    nb = copy.deepcopy(nb)
    meta = nb.get("metadata", {})
    nb["metadata"] = {k: meta[k] for k in KEEP_NOTEBOOK_METADATA if k in meta}
    kernel = nb.get("metadata", {}).get("kernelspec", {})
    nb["metadata"]["kernelspec"] = {
        "display_name": kernel.get("display_name", KERNELSPEC["display_name"]),
        "language": "python",
        "name": kernel.get("name", KERNEL),
    }
    nb["metadata"]["language_info"] = {"name": "python"}
    for cell in nb.get("cells", []):
        tags = cell.get("metadata", {}).get("tags")
        cell["metadata"] = {"tags": tags} if tags else {}
        source = cell.get("source", "")
        source_text = "".join(source) if isinstance(source, list) else str(source)
        cell["source"] = source_text.splitlines(keepends=True)
        if cell.get("cell_type") == "code":
            cell["outputs"] = coalesce_streams(cell.get("outputs", []))
            for output in cell["outputs"]:
                image = output.get("data", {}).get("image/png")
                if isinstance(image, str):
                    output["data"]["image/png"] = canonical_png(image)
    return nb


def dump(nb: dict, path: Path) -> None:
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def notebook_scratch_path(root: Path, relative_notebook: str) -> Path:
    """Give every notebook an isolated external work directory, including language mirrors."""
    return root / "notebook-work" / Path(relative_notebook).with_suffix("")


def staged_notebook_source(
    tmp_root: Path,
    relative_notebook: str,
    source_root: Path = ROOT,
    complete_trees: set[str] | None = None,
) -> Path:
    """Return a notebook in an isolated, input-complete copy of the product."""
    work = tmp_root / "repo"
    work.mkdir(parents=True, exist_ok=True)
    # Narrowly scoped lessons stage only their declared runtime inputs instead
    # of copying the full release-shaped data/docs/models/notebooks tree.
    relative = Path(relative_notebook)
    field_data_lesson = relative.as_posix() in {
        "notebooks/en/02-gravity/03-long-valley-time-lapse-processing.ipynb",
        "notebooks/es/02-gravity/03-long-valley-time-lapse-processing.ipynb",
    }
    joint_survey_lesson = relative.as_posix() in {
        "notebooks/en/07-joint/04-m11-physical-matrix-evidence.ipynb",
        "notebooks/es/07-joint/04-m11-physical-matrix-evidence.ipynb",
    }
    m12_checkpoint_lesson = relative.as_posix() in {
        "notebooks/en/08-learning/05-m12-velocity-checkpoint.ipynb",
        "notebooks/es/08-learning/05-m12-velocity-checkpoint.ipynb",
    }
    m12_nullspace_lesson = relative.as_posix() in {
        "notebooks/en/08-learning/06-nullspace-refinement-evidence.ipynb",
        "notebooks/es/08-learning/06-nullspace-refinement-evidence.ipynb",
    }
    m10_fwi_lesson = relative.as_posix() in {
        "notebooks/en/06-seismology/05-m10-fwi-case-matrix.ipynb",
        "notebooks/es/06-seismology/05-m10-fwi-case-matrix.ipynb",
    }
    seismic_lesson = relative.as_posix() in {
        "notebooks/en/06-seismology/04-m13-learned-phase-picking.ipynb",
        "notebooks/es/06-seismology/04-m13-learned-phase-picking.ipynb",
    }
    physical_station_lesson = relative.as_posix() in {
        "notebooks/en/02-gravity/05-supplied-physical-stations.ipynb",
        "notebooks/es/02-gravity/05-supplied-physical-stations.ipynb",
    }
    private_api_lesson = relative.as_posix() in {
        "notebooks/en/01-foundations/03-owner-scoped-project-jobs.ipynb",
        "notebooks/es/01-foundations/03-owner-scoped-project-jobs.ipynb",
    }
    compact_pipeline_lesson = (
        field_data_lesson or joint_survey_lesson or m12_checkpoint_lesson
        or m12_nullspace_lesson or m10_fwi_lesson
    )
    if physical_station_lesson:
        names = ("data-pipeline",)
    elif private_api_lesson:
        names = ("app", "scripts", "data-pipeline")
    elif compact_pipeline_lesson:
        names = ("data-pipeline",)
    elif seismic_lesson:
        names = ("data", "data-pipeline")
    else:
        names = ("data", "data-pipeline", "docs", "content", "models", "manuscripts", "notebooks")
    copied_trees = complete_trees if complete_trees is not None else set()
    for name in names:
        origin = source_root / name
        target = work / name
        if origin.exists() and name not in copied_trees:
            def ignore_generated(directory: str, entries: list[str]) -> set[str]:
                ignored = {entry for entry in entries if entry in {"__pycache__", ".ipynb_checkpoints"}}
                if name == "data" and Path(directory).resolve() == origin.resolve():
                    ignored.add("experiments")
                return ignored

            shutil.copytree(origin, target, ignore=ignore_generated, dirs_exist_ok=target.exists())
            copied_trees.add(name)
    if seismic_lesson:
        # The release stores the 5 MB browser model compressed. Materialize
        # the exact manifest-pinned ONNX bytes only in this isolated scratch
        # copy so the local pipeline can consume the same artifact as the web
        # build without committing a second, uncompressed model.
        asset_dir = work / "data/derived/phase/browser-assets/stead"
        manifest = json.loads((asset_dir / "manifest.json").read_text(encoding="utf-8"))
        model = manifest["model"]
        model_path = asset_dir / model["file"]
        compressed_path = asset_dir / f"{model['file']}.gz"
        if not model_path.is_file():
            model_bytes = gzip.decompress(compressed_path.read_bytes())
            if (len(model_bytes) != model["bytes"] or
                    hashlib.sha256(model_bytes).hexdigest() != model["sha256"]):
                raise ValueError("Compressed M13 ONNX bytes do not match the frozen manifest")
            model_path.write_bytes(model_bytes)
    if field_data_lesson:
        artifact = Path("data/derived/field/long-valley/1982-06_to_1999-07.json")
        origin = source_root / artifact
        target = work / artifact
        if origin.is_file() and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
    if joint_survey_lesson:
        receipt = Path(
            "docs/design/features/joint-survey-inversion/evidence/m11-final-precision-20261025.json"
        )
        origin = source_root / receipt
        target = work / receipt
        if origin.is_file() and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
    if m12_nullspace_lesson:
        receipt = Path("data/derived/v2/models/m12-nullspace-v1_1/receipt.json")
        origin = source_root / receipt
        target = work / receipt
        if origin.is_file() and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
    if m12_checkpoint_lesson:
        for relative_input in (
            Path("models/experimental/m12-velocity-cpu-20260928/receipt.json"),
            Path("models/experimental/m12-velocity-cpu-20260928/m12-velocity.npz"),
        ):
            origin = source_root / relative_input
            target = work / relative_input
            if origin.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, target)
    if m10_fwi_lesson:
        case_files = [Path("data/derived/v2/catalog.json")]
        case_files.extend(
            Path(f"data/derived/v2/{case_id}/reference.json")
            for case_id in ("FWI_LAYERED", "FWI_FAULT", "FWI_CYCLE_SKIP", "FWI_NOISY")
        )
        for relative_input in case_files:
            origin = source_root / relative_input
            target = work / relative_input
            if origin.is_file() and not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, target)
    if physical_station_lesson:
        for item in (Path("docs/methods/gravity-processing/examples/station-control.json"), relative):
            target = work / item
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_root / item, target)
    if private_api_lesson:
        contract = Path("docs/contracts/api.openapi.json")
        target = work / contract
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_root / contract, target)
    if private_api_lesson or seismic_lesson or field_data_lesson or joint_survey_lesson or m12_checkpoint_lesson or m12_nullspace_lesson or m10_fwi_lesson:
        origin = source_root / relative
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(origin, target)
    # The magnetic survey lessons execute these reviewed support modules from
    # their project-relative paths. They are notebook inputs just like the
    # pipeline and documentation trees above, not optional test-only fixtures.
    if relative.as_posix().endswith("05-m10-fwi-case-matrix.ipynb"):
        support_files = ("scripts/run_m10_lesson_worker.py",)
    elif physical_station_lesson or private_api_lesson or seismic_lesson or field_data_lesson or joint_survey_lesson or m12_checkpoint_lesson or m12_nullspace_lesson:
        support_files = ()
    else:
        support_files = (
        "tests/data/magnetic_survey_support.py",
        "tests/fixtures/magnetic_survey/generate.py",
        "scripts/run_m10_lesson_worker.py",
        )
    for support in support_files:
        origin = source_root / support
        target = work / support
        if origin.is_file() and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
    version = source_root / "VERSION"
    if version.is_file() and not (work / "VERSION").exists():
        shutil.copy2(version, work / "VERSION")
    return work / relative


def misplaced() -> list[str]:
    """Notebooks anywhere but ``notebooks/<language>/<topic>/<notebook>.ipynb``: the layout the static check holds, and the
    only one the runner executes."""
    out: list[str] = []
    for p in sorted(NOTEBOOKS.rglob("*.ipynb")) if NOTEBOOKS.is_dir() else []:
        parts = p.relative_to(NOTEBOOKS).parts
        if not (len(parts) == 3 and parts[0] in LANGS):
            out.append(p.relative_to(ROOT).as_posix())
    return out


def discover(only: list[str] | None) -> list[Path]:
    if only:
        paths = [
            (ROOT / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
            for value in only
        ]
        return list(dict.fromkeys(paths)) if all(path.is_file() for path in paths) else []
    return sorted(p for lang in LANGS for p in NOTEBOOKS.glob(f"{lang}/*/*.ipynb"))


def warm_matplotlib() -> None:
    """Build matplotlib's font cache before the kernels start, so its one-off message never lands in a notebook's stderr."""
    try:
        import matplotlib
        matplotlib.use("agg")
        import matplotlib.pyplot as plt
        plt.figure().text(0, 0, "warm")
        plt.close("all")
    except ImportError:
        pass


def execute(src: Path, dest: Path, pipeline_kernels: Path, notebook_tmp: Path) -> str | None:
    """Execute ``src`` in a fresh kernel in its own folder and write the clean result to ``dest``; None when it ran, else why not."""
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError

    nb = nbformat.read(src, as_version=4)
    notebook_tmp.mkdir(parents=True, exist_ok=True)
    for cell in nb.cells:  # a fresh run: no stale output or count survives
        if cell.cell_type == "code":
            cell.outputs, cell.execution_count = [], None
    kernel_name = nb.metadata.get("kernelspec", {}).get("name", KERNEL)
    source_root = Path(os.environ.get("CAOS_SOURCE_ROOT", ROOT)).resolve()
    kernels_dir = pipeline_kernels / "kernels"
    if kernel_name == "caos-pipeline":
        kernel_python = next(
            (path for path in (source_root / ".venv-pipeline" / "Scripts" / "python.exe",
                               source_root / ".venv-pipeline" / "bin" / "python") if path.is_file()),
            None,
        )
        if kernel_python is None:
            return "the notebook declares caos-pipeline, but .venv-pipeline is missing; run scripts/setup.ps1 -Gpu"
    else:
        kernel_python = venv_python() or Path(sys.executable)
    spec_dir = kernels_dir / kernel_name
    spec_dir.mkdir(parents=True, exist_ok=True)
    display_name = "CAOS Pipeline Python" if kernel_name == "caos-pipeline" else "CAOS Notebook Python"
    (spec_dir / "kernel.json").write_text(
        json.dumps({"argv": [str(kernel_python), "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                    "display_name": display_name, "language": "python"}),
        encoding="utf-8",
    )
    existing_jupyter_path = os.environ.get("JUPYTER_PATH", "")
    search_path = [str(pipeline_kernels)]
    if existing_jupyter_path and str(pipeline_kernels) not in existing_jupyter_path.split(os.pathsep):
        search_path.append(existing_jupyter_path)
    os.environ["JUPYTER_PATH"] = os.pathsep.join(search_path)
    # Let NotebookClient own the kernel manager. Passing a prebuilt manager can
    # transfer lifecycle ownership ambiguously and leave kernels alive after a run.
    # JUPYTER_PATH is scoped to this runner's disposable kernelspec directory.
    client = NotebookClient(nb, timeout=TIMEOUT_SECONDS, kernel_name=kernel_name,
                            resources={"metadata": {"path": str(src.parent)}}, allow_errors=False)
    client.create_kernel_manager()
    previous_temp_root = os.environ.get("CAOS_TEMP_ROOT")
    os.environ["CAOS_TEMP_ROOT"] = str(notebook_tmp)
    try:
        client.execute()
    except CellExecutionError as e:
        lines = str(e).strip().splitlines()
        detail = "\n".join(lines[-8:]) if lines else str(e)
        return f"{type(e).__name__}: {detail}"
    except Exception as e:  # a dead kernel, a timeout: the run fails and says why
        return f"{type(e).__name__}: {e}"
    finally:
        if client.km is not None:
            client._cleanup_kernel()
        if previous_temp_root is None:
            os.environ.pop("CAOS_TEMP_ROOT", None)
        else:
            os.environ["CAOS_TEMP_ROOT"] = previous_temp_root
    dump(strip_volatile(json.loads(nbformat.writes(nb))), dest)
    return None


def same_bytes(a: Path, b: Path) -> bool:
    """Compare canonical notebook content while ignoring declared volatile metadata."""
    left = strip_volatile(json.loads(a.read_text(encoding="utf-8")))
    right = strip_volatile(json.loads(b.read_text(encoding="utf-8")))
    return left == right


def within_declared_plot_tolerance(fresh: Path, committed: Path) -> bool:
    """Allow only explicitly declared, subpixel-scale solver raster variation."""
    import numpy as np
    from PIL import Image

    left = json.loads(fresh.read_text(encoding="utf-8"))
    right = json.loads(committed.read_text(encoding="utf-8"))
    tolerance = left.get("metadata", {}).get("caos", {}).get("render_tolerance")
    if (not tolerance or tolerance != right.get("metadata", {}).get("caos", {}).get("render_tolerance")
            or tolerance.get("kind") != "png-pixel-drift"):
        return False
    max_changed = float(tolerance["max_changed_pixel_fraction"])
    max_mae = float(tolerance["max_normalized_mean_absolute_error"])
    cells_left, cells_right = left.get("cells", []), right.get("cells", [])
    if len(cells_left) != len(cells_right):
        return False
    for one, two in zip(cells_left, cells_right):
        out_left, out_right = one.get("outputs", []), two.get("outputs", [])
        if len(out_left) != len(out_right):
            return False
        for output_left, output_right in zip(out_left, out_right):
            png_left = output_left.get("data", {}).get("image/png")
            png_right = output_right.get("data", {}).get("image/png")
            if png_left == png_right:
                continue
            if not isinstance(png_left, str) or not isinstance(png_right, str):
                return False
            try:
                with Image.open(io.BytesIO(base64.b64decode(png_left))) as image_left, \
                     Image.open(io.BytesIO(base64.b64decode(png_right))) as image_right:
                    if image_left.size != image_right.size or image_left.mode != image_right.mode:
                        return False
                    pixels_left = np.asarray(image_left).astype(np.int16)
                    pixels_right = np.asarray(image_right).astype(np.int16)
            except (OSError, ValueError):
                return False
            delta = np.abs(pixels_left - pixels_right)
            changed_fraction = float(np.mean(np.any(delta != 0, axis=-1)))
            normalized_mae = float(np.mean(delta) / 255.0)
            if changed_fraction > max_changed or normalized_mae > max_mae:
                return False
            output_left["data"]["image/png"] = "<declared-subpixel-render-variation>"
            output_right["data"]["image/png"] = "<declared-subpixel-render-variation>"
    return left == right


def output_differences(fresh: Path, committed: Path) -> str:
    """Locate notebook fields that disagree with a clean run so stale output and metadata can be diagnosed."""
    import numpy as np
    from PIL import Image

    left = json.loads(fresh.read_text(encoding="utf-8"))
    right = json.loads(committed.read_text(encoding="utf-8"))
    new_cells, old_cells = left.get("cells", []), right.get("cells", [])
    if len(new_cells) != len(old_cells):
        return "cell structure differs"
    categories: list[str] = []
    for key, label in (("id", "cell IDs"), ("source", "cell source"), ("metadata", "cell metadata"),
                       ("execution_count", "execution counts")):
        indexes = [
            str(index) for index, (new, old) in enumerate(zip(new_cells, old_cells))
            if new.get(key) != old.get(key)
            and (key not in {"execution_count"} or new.get("cell_type") == "code")
        ]
        if indexes:
            categories.append(f"{label} differ at " + ", ".join(indexes[:12]))
    output_indexes = [
        index for index, (new, old) in enumerate(zip(new_cells, old_cells))
        if new.get("cell_type") == "code" and new.get("outputs") != old.get("outputs")
    ]
    if output_indexes:
        previews = []
        for index in output_indexes[:4]:
            def preview(cell: dict) -> str:
                parts = []
                for output in cell.get("outputs", []):
                    data = output.get("data", {})
                    value = data.get("text/plain", output.get("text", ""))
                    parts.extend(value if isinstance(value, list) else [value])
                    old_png = data.get("image/png")
                    if isinstance(old_png, str):
                        parts.append(f"PNG bytes={len(old_png)}")
                return " ".join(str(part) for part in parts).replace("\n", " ")[:180]

            image_note = ""
            old_outputs, new_outputs = old_cells[index].get("outputs", []), new_cells[index].get("outputs", [])
            for old_output, new_output in zip(old_outputs, new_outputs):
                old_png = old_output.get("data", {}).get("image/png")
                new_png = new_output.get("data", {}).get("image/png")
                if isinstance(old_png, str) and isinstance(new_png, str) and old_png != new_png:
                    try:
                        with Image.open(io.BytesIO(base64.b64decode(old_png))) as old_image, \
                             Image.open(io.BytesIO(base64.b64decode(new_png))) as new_image:
                            old_pixels = np.asarray(old_image.convert("RGBA"), dtype=np.int16)
                            new_pixels = np.asarray(new_image.convert("RGBA"), dtype=np.int16)
                        if old_pixels.shape == new_pixels.shape:
                            delta = np.abs(old_pixels - new_pixels)
                            changed = float(np.mean(np.any(delta != 0, axis=-1)))
                            mae = float(np.mean(delta) / 255.0)
                            image_note = f" PNG changed={changed:.6g}, normalized-MAE={mae:.6g}"
                        else:
                            image_note = f" PNG dimensions differ: {old_pixels.shape} vs {new_pixels.shape}"
                    except (OSError, ValueError):
                        image_note = " PNG could not be decoded for comparison"
                    break
            previews.append(f"cell {index} old={preview(old_cells[index])!r} fresh={preview(new_cells[index])!r}{image_note}")
        categories.append("output cells differ at " + ", ".join(map(str, output_indexes[:12]))
                          + ("; " + "; ".join(previews) if previews else ""))
    for key in ("metadata", "nbformat", "nbformat_minor"):
        if left.get(key) != right.get(key):
            if key == "metadata":
                changed_keys = [
                    name for name in set(left.get(key, {})) | set(right.get(key, {}))
                    if left.get(key, {}).get(name) != right.get(key, {}).get(name)
                ]
                categories.append("notebook metadata differs: " + ", ".join(sorted(changed_keys)))
            else:
                categories.append(f"notebook {key} differs")
    return "; ".join(categories) if categories else "serialized notebook bytes differ"


def method_problems(selected_notebooks: list[Path] | None = None) -> list[str]:
    """What stops the run before any notebook executes: a method package of ``product.json`` that is not installed here or has no
    exact pin, and a notebook cell that defines a name a method package defines. The rules are the static check's, which this
    runner loads from the folder it lives in."""
    checker = Path(__file__).resolve().parent / "check_notebooks.py"
    if not checker.is_file():
        product = ROOT / "product.json"
        return ["scripts/check_notebooks.py is missing next to the runner, so the method packages cannot be checked"] if (
            product.is_file() and "method_packages" in product.read_text(encoding="utf-8")) else []
    spec = importlib.util.spec_from_file_location("check_notebooks_for_runner", checker)
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True  # --check writes nothing in the repository, not even a bytecode cache of the checker
    spec.loader.exec_module(module)
    methods, problems = module.method_state(ROOT, strict=True)
    notebook_paths = selected_notebooks if selected_notebooks is not None else list(NOTEBOOKS.glob("*/*/*.ipynb"))
    for path in sorted(notebook_paths) if methods else []:
        try:
            cells = json.loads(path.read_text(encoding="utf-8")).get("cells", [])
        except (OSError, ValueError):
            continue
        problems.extend(module.method_copy_findings(path.relative_to(ROOT).as_posix(), cells, methods))
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(prog="run_notebooks", description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="execute in-memory copies and save outputs under the temp root; write nothing in the repository")
    ap.add_argument("--tmp", metavar="DIR", help="the temp root of --check (default: the environment variable CAOS_TEMP_ROOT)")
    ap.add_argument("--only", metavar="PATH", action="append",
                    help="run one notebook (repeat to select several paths from the repository root)")
    ap.add_argument("--keep-results", action="store_true",
                    help="keep fresh --check notebooks under the temporary run folder for scientific review")
    ap.add_argument("--inner", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()

    if a.keep_results and not a.check:
        ap.error("--keep-results requires --check")

    temp_root: Path | None = None
    if a.check:
        named = a.tmp or os.environ.get("CAOS_TEMP_ROOT") or ""
        if not named.strip():
            print("run_notebooks: --check needs a temp root: pass --tmp DIR or set CAOS_TEMP_ROOT (the device's temp root)")
            return 2
        temp_root = Path(named).expanduser().resolve()
        if temp_root.exists() and not temp_root.is_dir():
            print(f"run_notebooks: the temp root {temp_root} is not a folder")
            return 2
    else:
        named = os.environ.get("CAOS_TEMP_ROOT") or ""
        if not named.strip():
            print("run_notebooks: set CAOS_TEMP_ROOT to the device-configured temporary directory before execution")
            return 2
        temp_root = Path(named).expanduser().resolve()

    temp_root.mkdir(parents=True, exist_ok=True)
    # jupyter_client places connection files through Python's tempfile module;
    # route those there too instead of the Windows profile's default temp folder.
    tempfile.tempdir = str(temp_root)
    os.environ["CAOS_TEMP_ROOT"] = str(temp_root)
    runtime_dir = temp_root / "jupyter-runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    os.environ["JUPYTER_RUNTIME_DIR"] = str(runtime_dir)

    try:
        directory = notebook_environment()
        py = venv_python(directory)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"run_notebooks: notebook environment is unavailable: {error}")
        return 2
    if py is None:
        print("run_notebooks: initialize the declared notebook runtime with scripts/setup.ps1 -Notebooks "
              "or scripts/setup.sh --notebooks; configure CAOS_VENVS_ROOT for external environments")
        return 2
    if Path(sys.prefix).resolve() != directory.resolve():
        if a.inner:
            print("run_notebooks: the inner runner is not using the declared notebook environment")
            return 2
        return subprocess.run([str(py), __file__, "--inner", *sys.argv[1:]], cwd=ROOT).returncode
    try:
        import nbclient  # noqa: F401
        import nbformat  # noqa: F401
    except ImportError:
        print("run_notebooks: nbclient and nbformat are not installed; build the notebook environment with "
              "scripts/setup.sh --notebooks (scripts/setup.ps1 -Notebooks on Windows)")
        return 2
    stray = misplaced()
    if stray:
        print(f"run_notebooks: no notebook ran; a notebook lives at {LAYOUT}: {', '.join(stray)}")
        return 1
    books = discover(a.only)
    if not books:
        print(f"run_notebooks: no notebook to run ({a.only or 'notebooks/*/*/*.ipynb'})")
        return 2
    problems = method_problems(books if a.only else None)
    if problems:
        print("run_notebooks: no notebook ran; the method packages of the product do not hold:")
        for line in problems:
            print(f"  - {line}")
        return 1
    os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")  # the kernels import data-pipeline/ by path: leave no cache behind
    # The M07 lesson invokes its separately pinned pyGIMLi solver from a temp copy during --check.
    os.environ.setdefault("CAOS_SOURCE_ROOT", str(ROOT))
    # M10 executes its solver through the GPU-capable pipeline environment. In
    # --check mode notebooks run from a release-shaped copy without virtualenvs,
    # so pass the explicit executable while keeping source/data imports local to
    # that isolated copy.
    source_root = Path(os.environ["CAOS_SOURCE_ROOT"]).resolve()
    pipeline_python = next((path for path in (
        source_root / ".venv-pipeline" / "Scripts" / "python.exe",
        source_root / ".venv-pipeline" / "bin" / "python",
    ) if path.is_file()), None)
    if pipeline_python is not None:
        os.environ.setdefault("CAOS_PIPELINE_PYTHON", str(pipeline_python))
    warm_matplotlib()
    kernel_tmp = tempfile.TemporaryDirectory(prefix="caos-notebook-kernels-", dir=str(temp_root))
    pipeline_kernels = Path(kernel_tmp.name)
    search_path = [str(pipeline_kernels)]
    existing_jupyter_path = os.environ.get("JUPYTER_PATH")
    if existing_jupyter_path:
        search_path.append(existing_jupyter_path)
    os.environ["JUPYTER_PATH"] = os.pathsep.join(search_path)
    # Always execute from a release-shaped copy. Normal notebook regeneration
    # previously ran directly from the checkout, so compressed release assets
    # (notably M13's ONNX model) were absent even though --check materialized
    # and verified them in its isolated copy.
    tmp_root = Path(tempfile.mkdtemp(prefix="run-notebooks-", dir=temp_root))
    failures: list[str] = []
    complete_staged_trees: set[str] = set()
    try:
        for book in books:
            rel = book.relative_to(ROOT).as_posix()
            notebook_tmp = notebook_scratch_path(tmp_root, rel)
            # Execute against an isolated release-shaped tree, including
            # trained/released model files, in both check and regeneration
            # modes. Only the final notebook destination differs by mode.
            src = staged_notebook_source(tmp_root, rel, complete_trees=complete_staged_trees)
            if a.check:
                fresh = tmp_root / "results" / rel
                fresh.parent.mkdir(parents=True, exist_ok=True)
            else:
                fresh = book
            why = execute(src, fresh, pipeline_kernels, notebook_tmp)
            if why is None and a.check and not same_bytes(fresh, book) and not within_declared_plot_tolerance(fresh, book):
                why = ("stale: the committed outputs differ from a fresh run (" + output_differences(fresh, book) + "); "
                       "run scripts/run_notebooks.py and commit the result")
            if why is None:
                print(f"  ran   {rel}", flush=True)
            else:
                failures.append(rel)
                print(f"  FAIL  {rel}: {why}", flush=True)
    finally:
        if a.check and a.keep_results:
            shutil.rmtree(tmp_root / "repo", ignore_errors=True)
            shutil.rmtree(tmp_root / "notebook-work", ignore_errors=True)
            print(f"  fresh notebook outputs retained at {tmp_root / 'results'}", flush=True)
        else:
            shutil.rmtree(tmp_root, ignore_errors=True)
        kernel_tmp.cleanup()
    if failures:
        print(f"run_notebooks: {len(failures)} of {len(books)} notebooks failed: {', '.join(failures)}")
        return 1
    print(f"run_notebooks: OK, {len(books)} notebooks executed top to bottom in fresh kernels" + (" (check, nothing written)" if a.check else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

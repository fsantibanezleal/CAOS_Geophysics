"""Build local PDF-only publication candidates. Never contacts a deposit service."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = {
    "geometry-normalized-traveltime-refinement-v001": "publication-preprint",
    "inverse-earth-studio-report-0.04.003": "publication-report",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, cwd):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"{command[0]} failed:\n{result.stdout[-3000:]}\n{result.stderr[-1000:]}")
    return result.stdout


def prepare(output, manage):
    output, manage = output.resolve(), manage.resolve()
    if output == ROOT or ROOT in output.parents or output.exists():
        raise ValueError("Use a new output directory outside the checkout")
    tools = manage / "tools/zenodo"
    spec = importlib.util.spec_from_file_location("publication_file_set", tools / "publication_file_set.py")
    file_set = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(file_set)  # Pure file-set check, no publisher imports.
    engine = shutil.which("xelatex")
    extract = shutil.which("pdftotext")
    if not engine or not extract:
        raise RuntimeError("xelatex and pdftotext must be installed")
    run([sys.executable, "-B", str(tools / "check_manuscript_depth.py"), str(ROOT)], ROOT)
    output.mkdir(parents=True)
    receipts = []
    for slug, resource in DOCUMENTS.items():
        source = ROOT / "manuscripts" / slug
        run([sys.executable, "-B", str(tools / "check_manuscript_voice.py"), str(source)], ROOT)
        meta = json.loads((source / "publication-meta.json").read_text(encoding="utf-8"))
        tex = (source / "main.tex").read_text(encoding="utf-8")
        title = re.search(r"\\title\{([^{}]+)\}", tex)
        version = re.search(r"\\newcommand\{\\docversion\}\{([^{}]+)\}", tex)
        if not title or title[1] != meta["title"] or not version:
            raise ValueError(f"{slug}: title or version mismatch")
        build = output / "_build" / slug
        build.mkdir(parents=True)
        # TeX searches the working directory for old auxiliary files even with
        # -output-directory. Build from a clean tree to exclude stale checkout state.
        for asset in source.rglob("*"):
            if (asset.is_file() and "__pycache__" not in asset.parts
                    and asset.suffix.lower() in {".tex", ".bib", ".pdf", ".png"}
                    and asset != source / "main.pdf"):
                target = build / asset.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(asset, target)
        for _ in range(3):
            run([engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                 "main.tex"], build)
        log = (build / "main.log").read_text(encoding="utf-8", errors="replace")
        if re.search(r"undefined (?:references|citations)|(?:Citation|Reference) .+ undefined", log, re.I):
            raise ValueError(f"{slug}: unresolved references or citations")
        if re.search(r"Overfull \\hbox \((?:[1-9]\d{1,}|\d{3,})(?:\.\d+)?pt too wide\)", log):
            raise ValueError(f"{slug}: text overflow of at least 10pt; inspect build log")
        pdf = build / "main.pdf"
        if not pdf.read_bytes().startswith(b"%PDF-"):
            raise ValueError(f"{slug}: invalid PDF")
        page = run([extract, "-f", "1", "-l", "1", "-layout", str(pdf), "-"], source)
        if version[1] not in page:
            raise ValueError(f"{slug}: version missing from first page")
        record = output / slug / "record"
        record.mkdir(parents=True)
        shutil.copyfile(pdf, record / "main.pdf")
        file_set.require_manuscript_pdf_only({"resource_type": {"id": resource}},
                                            [ {"key": p.name} for p in record.iterdir() ], "main.pdf")
        local_meta = dict(meta, resource_type={"id": resource}, version=version[1])
        (record.parent / "meta.json").write_text(json.dumps(local_meta, indent=2, ensure_ascii=False)+"\n",
                                                 encoding="utf-8")
        inputs = {p.relative_to(source).as_posix(): digest(p) for p in sorted(source.rglob("*"))
                  if p.is_file() and "__pycache__" not in p.parts
                  and p.suffix.lower() in {".tex", ".in", ".pdf", ".png", ".json", ".npz", ".py", ".ps1"}
                  and p != source / "main.pdf"}
        receipts.append({"slug": slug, "resource_type": resource, "version": version[1],
                         "pdf_sha256": digest(record / "main.pdf"),
                         "metadata_sha256": digest(record.parent / "meta.json"),
                         "source_sha256": inputs})
    (output / "local-receipt.json").write_text(json.dumps(
        {"status": "local_candidates_only", "documents": receipts}, indent=2)+"\n", encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manage-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(prepare(args.output, args.manage_root))


if __name__ == "__main__":
    main()

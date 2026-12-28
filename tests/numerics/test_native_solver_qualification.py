import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "native_qualification", ROOT / "scripts/qualify_native_solver_memory.py")
qualification = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qualification)


class SourceBinding(unittest.TestCase):
    def test_exact_inventory_and_revision_are_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {}
            for name in qualification.FILES:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
            revision = "a" * 40
            raw = json.dumps({"revision": revision, "files": files}).encode()
            (root / "manifest.json").write_bytes(raw)
            manifest_sha = qualification.digest(raw)
            qualification.bind(root, manifest_sha, revision)
            with self.assertRaises(ValueError):
                qualification.bind(root, manifest_sha, "b" * 40)
            (root / "data-pipeline/ert.py").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                qualification.bind(root, manifest_sha, revision)


if __name__ == "__main__":
    unittest.main()

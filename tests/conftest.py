from pathlib import Path
import os
import sys

# Numerical acceptance tests use the same deterministic native thread policy as
# the local scientific CLIs; set it before any test imports NumPy/SciPy.
for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"data-pipeline"))

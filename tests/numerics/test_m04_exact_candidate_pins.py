"""No fit or held-out values are needed for these source-pin controls."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_exact_candidate as candidate


def test_exact_candidate_pins_match_installed_sources():
    pin, manifest = candidate.verify_pins()
    assert len(pin) == 64
    assert manifest['sources']['physical_nonlinear_optimizer.py'] == candidate.optimizer.SOURCE_SHA256


def test_exact_candidate_rejects_modified_source_pin(monkeypatch):
    manifest = json.loads(candidate.PINS.read_bytes())
    manifest['sources']['magnetic_inverse.py'] = '0' * 64
    class ChangedPins:
        def read_bytes(self):
            return json.dumps(manifest).encode()
    monkeypatch.setattr(candidate, 'PINS', ChangedPins())
    with pytest.raises(ValueError, match='exact_candidate_source_mismatch:magnetic_inverse.py'):
        candidate.verify_pins()


@pytest.mark.parametrize('fold,beta', [(-1, 1.), (3, 1.), (True, 1.), (0, 2.), (0, float('nan'))])
def test_exact_candidate_refuses_non_development_or_unfrozen_policy(fold, beta):
    with pytest.raises(ValueError, match='exact_candidate_development_contract'):
        candidate.fit_exact_candidate(b'', fold, beta)

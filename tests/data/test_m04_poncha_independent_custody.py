"""Failure controls for the read-only Poncha custody verifier."""

from io import BytesIO
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from verify_m04_poncha_custody import verify


@pytest.mark.parametrize('raw', [b'{}', b'\x00' * 65537], ids=['untrusted', 'oversized'])
def test_unpinned_report_rejected_before_archive_open(monkeypatch, raw):
    report = Path('untrusted.json')

    def open_report(path, *args, **kwargs):
        assert path == report
        return BytesIO(raw)

    monkeypatch.setattr(Path, 'open', open_report)
    with pytest.raises(ValueError, match='poncha_report_identity'):
        verify(Path('must-not-open.zip'), report)

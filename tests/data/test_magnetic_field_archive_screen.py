import io
from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
from magnetic_field_archive_screen import _rows, inspect_zip, screen


def archive(names):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w') as z:
        for name in names:
            z.writestr(name, 'timestamp,Bx,By,Bz,B norm\n1,2,3,4,5\n')
    return raw.getvalue()


def test_repeat_inventory_is_not_a_noise_estimate():
    result = inspect_zip(archive(['day1/point.csv', 'day2/point.csv']), repeated=True)
    assert result['rows'] == 2
    assert result['filename_session_count_histogram'] == {2: 1}
    assert len(result['members']) == 2


def test_reject_unsafe_archive_and_changed_headers():
    with pytest.raises(ValueError, match='unsafe'):
        inspect_zip(archive(['../point.csv']))
    with pytest.raises(ValueError, match='header'):
        _rows(b'x,y\n1,2\n', ['timestamp'])


def test_missing_pinned_source_fails_closed(tmp_path):
    with pytest.raises(FileNotFoundError):
        screen(tmp_path)

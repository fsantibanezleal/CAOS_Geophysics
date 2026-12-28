"""Verify the pinned local Yesan and La Corona archives without scoring measurements."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
from magnetic_field_archive_screen import screen
from sources import local_data_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = local_data_root()
    source, output = args.source_root.resolve(), args.output.resolve()
    if (not args.source_root.is_absolute() or not args.output.is_absolute() or args.output.is_symlink()
        or root not in source.parents or root not in output.parents or output.exists()):
        parser.error('source and new output must be under the external data root')
    result = screen(source)
    result['screen_source_sha256'] = hashlib.sha256((Path(__file__).resolve().parents[1]/'data-pipeline/magnetic_field_archive_screen.py').read_bytes()).hexdigest()
    raw = json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    with output.open('xb') as stream:
        stream.write(raw)
    print('screen SHA-256', hashlib.sha256(raw).hexdigest(), 'eligible', result['field_eligible'])


if __name__ == '__main__':
    main()

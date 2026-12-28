"""Read-only custody and schema screen for two reviewed CC BY field archives.

This does not infer noise, sensor coordinates, inducing field or independence.
No magnetic values are scored or passed to an inverse.
"""
from collections import Counter, defaultdict
import csv
import hashlib
import io
from pathlib import Path, PurePosixPath
import zipfile

PINS = {
    'm04-zenodo-21441974/1m distance data along 90m section.zip': 'cfcd75495fbf7ab72ab6390c533ba6a14e55db4ae9de97475dbb43ea13342bc9',
    'm04-zenodo-21441974/9 repetition dataset_selected points.zip': '0a00b2f82ec06ae7b010307318b87f25e014774d1eddb9552665689a06721b8f',
    'm04-zenodo-21441974/paper-pmc.xml': 'b0f1fdec28ff7689f22c8608c350168ed1a121ebb69ead8fe8e90dd9c42d6b55',
    'm04-zenodo-19338472/Corona_scalar_mag_data.csv': '83ca9e9cea7af676a383dcce74aa0df1a42c77eec6014d0cf60638970c8ff768',
    'm04-zenodo-19338472/Corona_fluxgate_mag_data.csv': '639111f448a8952bf27962dee83a09a23a03783a99a005d836c159c7aeca2513',
    'm04-zenodo-19338472/Readme_Corona_scalar_mag_data.md': '16084be1658618fad1575b83dd386fc60a4a89991d8dfd0d8904b0e64b862ec7',
    'm04-zenodo-19338472/Readme_Corona_fluxgate_mag_data.md': 'c71dca5d2ede95ae9d2b75c0ebc3a178b7c137a2e0fc7816b508c61b2bb32ddc',
}


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _rows(raw, expected=None):
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
    header = next(reader, None)
    if not header or (expected is not None and header != expected):
        raise ValueError('unexpected source column header')
    count = 0
    for row in reader:
        if len(row) != len(header):
            raise ValueError('source row width mismatch')
        count += 1
    return dict(header=header, rows=count, sha256=_sha(raw))


def inspect_zip(raw, repeated=False):
    members, sessions = [], defaultdict(set)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 300 or sum(x.file_size for x in entries) > 40_000_000:
            raise ValueError('archive exceeds reviewed bounds')
        seen = set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in entry.filename
                or entry.filename in seen or entry.file_size > 4_000_000):
                raise ValueError('unsafe or oversized member')
            seen.add(entry.filename)
            if entry.is_dir():
                continue
            if entry.filename == 'ascon_approach slab_concrete 1m distance.zip' and not repeated:
                with archive.open(entry) as stream:
                    content = stream.read(4_000_001)
                if len(content) != entry.file_size:
                    raise ValueError('nested archive length mismatch')
                members.append(dict(path=entry.filename, rows=0, header=[], sha256=_sha(content),
                                    role='nested_archive_not_expanded'))
                continue
            if entry.file_size > 200_000:
                raise ValueError('oversized CSV member')
            if path.suffix.lower() != '.csv':
                raise ValueError('unexpected archive member')
            with archive.open(entry) as stream:
                content = stream.read(200_001)
            if len(content) != entry.file_size:
                raise ValueError('member length mismatch')
            result = _rows(content, ['timestamp', 'Bx', 'By', 'Bz', 'B norm'])
            members.append(dict(path=entry.filename, **result))
            if repeated:
                if len(path.parts) != 2:
                    raise ValueError('unexpected repeat directory structure')
                sessions[path.name].add(path.parts[0])
    members.sort(key=lambda x: x['path'])
    return dict(member_count=len(members), rows=sum(m['rows'] for m in members),
                member_inventory_sha256=_sha(__import__('json').dumps(members, sort_keys=True,
                    separators=(',', ':')).encode()),
                filename_session_count_histogram=dict(sorted(Counter(len(v) for v in sessions.values()).items())),
                members=members)


def screen(root):
    root = Path(root).resolve()
    files = {}
    for name, expected in PINS.items():
        path = root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or path.stat().st_size > 16*1024**2:
            raise ValueError('unsafe source path or size')
        raw = path.read_bytes()
        if _sha(raw) != expected:
            raise ValueError('source hash mismatch: ' + name)
        files[name] = raw
    dense = 'm04-zenodo-21441974/1m distance data along 90m section.zip'
    repeat = 'm04-zenodo-21441974/9 repetition dataset_selected points.zip'
    corona = {name: _rows(raw) for name, raw in files.items() if name.endswith('.csv')}
    return dict(schema='m04-field-archive-screen-1', source_pins=PINS,
                yesan=dict(dense=inspect_zip(files[dense]), repeats=inspect_zip(files[repeat], True)),
                corona=corona, field_eligible=False, predictive_score=None,
                outer_evaluation_performed=False, method_accepted=False)

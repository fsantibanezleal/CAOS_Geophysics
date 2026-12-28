"""Create and verify a bounded Git object proof for the migration inventory."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess

from prepare_service_release import safe_relative

SCHEMA = 'geophysics.migration-git-proof/v1'
PREFIX = ('app', 'migrations', 'versions')
MAX_BYTES = 4 * 1024**2
MAX_OBJECTS = 512
MAX_FILES = 128
OID = re.compile(r'[0-9a-f]{40}')


def object_id(kind: str, raw: bytes) -> str:
    return hashlib.sha1(f'{kind} {len(raw)}\0'.encode('ascii') + raw).hexdigest()


def tree_entries(raw: bytes) -> dict[bytes, tuple[str, str]]:
    entries, offset, previous = {}, 0, None
    while offset < len(raw):
        end = raw.find(b'\0', offset)
        if end < 0 or end + 21 > len(raw):
            raise ValueError('malformed Git tree')
        mode, separator, name = raw[offset:end].partition(b' ')
        if (not separator or mode not in (b'40000', b'100644', b'100755', b'120000', b'160000')
                or not name or b'/' in name or name in (b'.', b'..') or name in entries):
            raise ValueError('invalid Git tree entry')
        order = name + (b'/' if mode == b'40000' else b'')
        if previous is not None and order <= previous:
            raise ValueError('noncanonical Git tree order')
        previous = order
        entries[name] = (mode.decode('ascii'), raw[end + 1:end + 21].hex())
        if len(entries) > 8192:
            raise ValueError('Git tree entry count exceeded')
        offset = end + 21
    return entries


def inventory(revision: str, fetch) -> dict:
    if not isinstance(revision, str) or not OID.fullmatch(revision):
        raise ValueError('exact bootstrap Git revision required')
    seen, total = {}, 0

    def read(kind, oid):
        nonlocal total
        if oid in seen:
            if seen[oid][0] != kind:
                raise ValueError('Git object type differs')
            return seen[oid][1]
        if len(seen) >= MAX_OBJECTS:
            raise ValueError('Git object count exceeded')
        raw = fetch(kind, oid)
        total += len(raw)
        if total > MAX_BYTES or object_id(kind, raw) != oid:
            raise ValueError('Git object hash or size differs')
        seen[oid] = (kind, raw)
        return raw

    commit = read('commit', revision)
    header, separator, _ = commit.partition(b'\n\n')
    lines = header.split(b'\n')
    if (not separator or not re.fullmatch(rb'tree [0-9a-f]{40}', lines[0])
            or any(line.startswith(b'tree ') for line in lines[1:])):
        raise ValueError('invalid Git commit tree')
    tree = lines[0][5:].decode('ascii')
    for part in PREFIX:
        entry = tree_entries(read('tree', tree)).get(part.encode('ascii'))
        if entry is None or entry[0] != '40000':
            raise ValueError('migration Git tree missing')
        tree = entry[1]

    result, folded = {}, set()

    def walk(oid, prefix, depth):
        if depth > 8:
            raise ValueError('migration Git tree depth exceeded')
        for name, (mode, child) in tree_entries(read('tree', oid)).items():
            try:
                path = safe_relative(prefix + '/' + name.decode('ascii'))
            except (UnicodeError, ValueError) as exc:
                raise ValueError('unsafe migration Git path') from exc
            if path.casefold() in folded:
                raise ValueError('duplicate migration Git path')
            folded.add(path.casefold())
            if len(folded) > 256:
                raise ValueError('migration Git entry count exceeded')
            if mode == '40000':
                walk(child, path, depth + 1)
            elif mode == '100644':
                raw = read('blob', child)
                result[path] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
                if len(result) > MAX_FILES:
                    raise ValueError('migration file count exceeded')
            else:
                raise ValueError('migration Git tree requires regular nonexecutable files')

    walk(tree, '/'.join(PREFIX), 0)
    if not result:
        raise ValueError('empty migration Git inventory')
    return result, set(seen)


def verify(proof: dict, revision: str) -> dict:
    if (not isinstance(proof, dict) or set(proof) != {'schema', 'source_revision', 'objects'}
            or proof['schema'] != SCHEMA or proof['source_revision'] != revision
            or not isinstance(proof['objects'], dict) or not 1 <= len(proof['objects']) <= MAX_OBJECTS):
        raise ValueError('invalid migration Git proof identity')
    objects = proof['objects']
    if any(not isinstance(k, str) or not OID.fullmatch(k) or not isinstance(v, str)
           for k, v in objects.items()) or sum(len(v) for v in objects.values()) > 4 * ((MAX_BYTES + 2) // 3) + 4 * MAX_OBJECTS:
        raise ValueError('invalid migration Git proof objects')

    def fetch(kind, oid):
        if oid not in objects:
            raise ValueError('missing migration Git object')
        try:
            raw = base64.b64decode(objects[oid], validate=True)
        except (ValueError, TypeError) as exc:
            raise ValueError('invalid Git object encoding') from exc
        if base64.b64encode(raw).decode('ascii') != objects[oid]:
            raise ValueError('noncanonical Git object encoding')
        return raw

    result, used = inventory(revision, fetch)
    if used != set(objects):
        raise ValueError('unexpected migration Git objects')
    return result


def create(repository: Path, revision: str) -> dict:
    objects = {}

    def fetch(kind, oid):
        command = ['git', '--no-replace-objects', '-C', str(repository), 'cat-file']
        def git(*args):
            return subprocess.run([*command, *args], check=True, capture_output=True, timeout=30).stdout
        if git('-t', oid).strip() != kind.encode('ascii'):
            raise ValueError('unexpected Git object type')
        size = int(git('-s', oid))
        if not 0 <= size <= MAX_BYTES:
            raise ValueError('Git object size exceeded')
        raw = git(kind, oid)
        if len(raw) != size:
            raise ValueError('Git object size differs')
        objects[oid] = base64.b64encode(raw).decode('ascii')
        return raw

    inventory(revision, fetch)
    proof = {'schema': SCHEMA, 'source_revision': revision, 'objects': objects}
    verify(proof, revision)
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    proof = create(args.repository, args.revision)
    with args.output.open('x', encoding='ascii', newline='\n') as handle:
        json.dump(proof, handle, sort_keys=True, separators=(',', ':'))
        handle.write('\n')


if __name__ == '__main__':
    main()

"""Descriptor-relative POSIX file and directory barriers.

Only the measured Linux-local platform can qualify these mechanisms. Windows
is explicitly unsupported here. Callers retain the physical writer lease for
the whole operation; this class does not replace all-writer exclusion.
"""

import hashlib
import os
from pathlib import Path
import stat
import time

from app.physical_contract import integer, require, sha


class PrivateFiles:
    def __init__(self, root):
        require(os.name == "posix" and hasattr(os, "O_NOFOLLOW"), "physical_posix_required")
        path = Path(root)
        self.root_path = path
        require(path.is_absolute() and path != Path(path.anchor), "physical_external_root_required")
        # Walk from the filesystem root without following any directory link.
        descriptor = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        chain = []
        descriptors = [descriptor]
        try:
            for part in path.parts[1:]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=descriptor)
                descriptors.append(child)
                chain.append((descriptor, part, self._identity(os.fstat(child))))
                descriptor = child
                try:
                    marker = os.stat(".git", dir_fd=descriptor, follow_symlinks=False)
                except FileNotFoundError:
                    marker = None
                require(marker is None, "physical_external_root_required")
            self.fd = descriptor
            self.chain = chain
            self.descriptors = descriptors
            info = os.fstat(descriptor)
            require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
                    "physical_private_root_owner_mode")
            self.pid = os.getpid()
            self.identity = self._identity(os.fstat(self.fd))
        except BaseException:
            for opened in reversed(descriptors):
                os.close(opened)
            raise

    @staticmethod
    def _identity(value):
        return value.st_dev, value.st_ino

    @staticmethod
    def _parts(key):
        require(type(key) is str and 0 < len(key.encode()) <= 512 and "\\" not in key and "\0" not in key,
                "physical_file_key")
        parts = key.split("/")
        require(all(p and p not in (".", "..") for p in parts) and len(parts) <= 8, "physical_file_key")
        return parts

    def _parent(self, key):
        self.check_root()
        parts = self._parts(key)
        descriptor = os.dup(self.fd)
        os.set_inheritable(descriptor, False)
        try:
            for part in parts[:-1]:
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=descriptor)
                if os.fstat(child).st_dev != self.identity[0]:
                    os.close(child)
                    require(False, "physical_cross_device")
                os.close(descriptor)
                descriptor = child
            return descriptor, parts[-1]
        except BaseException:
            os.close(descriptor)
            raise

    def check_root(self):
        require(self.fd is not None and os.getpid() == self.pid
                and self._identity(os.fstat(self.fd)) == self.identity, "physical_root_identity")
        for parent, name, identity in self.chain:
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            require(stat.S_ISDIR(info.st_mode) and self._identity(info) == identity, "physical_root_replaced")

    def _open(self, parent, name):
        descriptor = os.open(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_dev == self.identity[0],
                    "physical_file_identity")
            return descriptor
        except BaseException:
            os.close(descriptor)
            raise

    def _read(self, descriptor, cap):
        integer(cap, 1, 1073741824)
        before = os.fstat(descriptor)
        require(before.st_size <= cap, "physical_file_limit")
        pieces, total, hasher = [], 0, hashlib.sha256()
        while True:
            piece = os.read(descriptor, min(65536, cap + 1 - total))
            if not piece:
                break
            total += len(piece)
            require(total <= cap, "physical_file_limit")
            hasher.update(piece)
            pieces.append(piece)
        after = os.fstat(descriptor)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_nlink) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink),
                "physical_file_changed")
        require(total == before.st_size, "physical_file_changed")
        return b"".join(pieces), hasher.hexdigest(), before

    def read(self, key, *, cap, expected_bytes=None, expected_sha256=None):
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = self._open(parent, name)
            body, digest, info = self._read(descriptor, cap)
            if expected_bytes is not None:
                integer(expected_bytes, 0, cap)
                require(len(body) == expected_bytes, "physical_file_bytes")
            if expected_sha256 is not None:
                sha(expected_sha256)
                require(digest == expected_sha256, "physical_file_hash")
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    "physical_file_replaced")
            return body
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def names(self, key, *, limit):
        """Bounded no-follow names for an independently declared control directory."""
        integer(limit, 1, 100000)
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=parent)
            require(os.fstat(descriptor).st_dev == self.identity[0], "physical_cross_device")
            result = []
            with os.scandir(descriptor) as entries:
                for entry in entries:
                    require(len(result) < limit, "physical_directory_count")
                    result.append(entry.name)
            self.check_root()
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) ==
                    self._identity(os.fstat(descriptor)), "physical_directory_replaced")
            return result
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def private_directory_identity(self, key):
        """Retained custody requires owned private directories, not just type."""
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=parent)
            info = os.fstat(descriptor)
            require(info.st_dev == self.identity[0] and info.st_uid == os.geteuid()
                    and not stat.S_IMODE(info.st_mode) & 0o077, 'physical_private_directory')
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    'physical_directory_replaced')
            self.check_root()
            return dict(device=info.st_dev, inode=info.st_ino)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def require_absent(self, key):
        """Prove a declared path absent without following links. Caller holds exclusion."""
        parts = self._parts(key)
        self.check_root()
        descriptor = os.dup(self.fd)
        chain = []
        try:
            for index, part in enumerate(parts):
                try:
                    info = os.stat(part, dir_fd=descriptor, follow_symlinks=False)
                except FileNotFoundError:
                    for parent, name, identity in chain:
                        require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == identity,
                                'physical_directory_replaced')
                    self.check_root()
                    return
                require(index < len(parts)-1 and stat.S_ISDIR(info.st_mode)
                        and info.st_dev == self.identity[0], 'physical_path_present_or_unsafe')
                child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
                                dir_fd=descriptor)
                if self._identity(os.fstat(child)) != self._identity(info):
                    os.close(child)
                    require(False, 'physical_directory_replaced')
                chain.append((descriptor, part, self._identity(info)))
                descriptor = child
        finally:
            os.close(descriptor)
            for parent, _, _ in reversed(chain):
                os.close(parent)

    def private_member(self, key, *, cap, expected_bytes=None, expected_sha256=None):
        """Held no-follow byte/identity/mode proof for literal archive members."""
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = self._open(parent, name)
            before = os.fstat(descriptor)
            require(before.st_uid == os.geteuid() and not stat.S_IMODE(before.st_mode) & 0o077,
                    'physical_private_member')
            body, digest, info = self._read(descriptor, cap)
            after = os.fstat(descriptor)
            require(before.st_mode == after.st_mode and before.st_uid == after.st_uid,
                    'physical_file_changed')
            if expected_bytes is not None:
                require(len(body) == integer(expected_bytes, 0, cap), 'physical_file_bytes')
            if expected_sha256 is not None:
                require(digest == sha(expected_sha256), 'physical_file_hash')
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    'physical_file_replaced')
            self.check_root()
            return body, dict(device=info.st_dev, inode=info.st_ino, bytes=len(body), sha256=digest)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def scan_joint_member(self, key, *, byte_count, sha256, descriptor):
        """Stream an M11 native member without retaining its potentially large bytes."""
        from app.physical_joint_custody import scan_stream

        parent, name = self._parent(key)
        file_descriptor = None
        stream_descriptor = None
        try:
            file_descriptor = self._open(parent, name)
            before = os.fstat(file_descriptor)
            require(before.st_uid == os.geteuid() and not stat.S_IMODE(before.st_mode) & 0o077,
                    "physical_private_member")
            require(before.st_size == integer(byte_count, 1, 256 * 1024**2), "physical_file_bytes")
            stream_descriptor = os.dup(file_descriptor)
            with os.fdopen(stream_descriptor, "rb", closefd=True) as stream:
                stream_descriptor = None
                measured = scan_stream(stream, byte_count=byte_count, sha256=sha256, descriptor=descriptor)
            after = os.fstat(file_descriptor)
            require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns,
                     before.st_nlink, before.st_mode, before.st_uid) ==
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns,
                     after.st_nlink, after.st_mode, after.st_uid), "physical_file_changed")
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(after),
                    "physical_file_replaced")
            self.check_root()
            return measured
        finally:
            if stream_descriptor is not None:
                os.close(stream_descriptor)
            if file_descriptor is not None:
                os.close(file_descriptor)
            os.close(parent)

    def directory_identity(self, key):
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=parent)
            info = os.fstat(descriptor)
            require(info.st_dev == self.identity[0], "physical_cross_device")
            self.check_root()
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) ==
                    self._identity(info), "physical_directory_replaced")
            return dict(device=info.st_dev, inode=info.st_ino)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def verify_directory(self, key, *, expected_files, expected_directories=()):
        """Exact closed namespace check, not a recursive cleanup/sweep."""
        require(type(expected_files) in (list, tuple, set) and type(expected_directories) in (list, tuple, set),
                "physical_directory_declaration")
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=parent)
            require(set(os.listdir(descriptor)) == set(expected_files) | set(expected_directories), "physical_directory_inventory")
            for leaf in expected_files:
                require(len(self._parts(leaf)) == 1, "physical_directory_leaf")
                child = self._open(descriptor, leaf)
                os.close(child)
            for leaf in expected_directories:
                require(len(self._parts(leaf)) == 1, "physical_directory_leaf")
                info = os.stat(leaf, dir_fd=descriptor, follow_symlinks=False)
                require(stat.S_ISDIR(info.st_mode) and info.st_dev == self.identity[0], "physical_directory_identity")
            self.check_root()
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def census(self, expected, *, empty_directories=()):
        """Complete bounded namespace/byte audit under the caller's exclusion.

        Unknown names/types are refused BEFORE hashing their bodies. All files
        are declared by trusted SQL/slot registries, not discovered/adopted.
        No deletion, charge release or native writer-exclusion claim follows.
        """
        require(type(expected) is dict and len(expected) <= 100000, "physical_census_declaration")
        require(type(empty_directories) in (list, tuple, set) and len(empty_directories) <= 100000,
                "physical_census_declaration")
        directories = {""}
        for key, record in expected.items():
            parts = self._parts(key)
            require(type(record) is dict and set(record) == {"cap", "bytes", "sha256", "required"},
                    "physical_census_record")
            integer(record["cap"], 1, 1073741824)
            require(type(record["required"]) is bool, "physical_census_record")
            if record["bytes"] is not None:
                integer(record["bytes"], 0, record["cap"])
            if record["sha256"] is not None:
                sha(record["sha256"])
            for count in range(1, len(parts)):
                directories.add("/".join(parts[:count]))
        for key in empty_directories:
            parts = self._parts(key)
            for count in range(1, len(parts)+1):
                directories.add("/".join(parts[:count]))
        require(not set(expected) & directories, "physical_census_namespace_overlap")
        self.check_root()
        deadline = time.monotonic()+600
        result, count, total = {}, 0, 0

        def current():
            require(time.monotonic() <= deadline, "physical_census_deadline")

        def visit(descriptor, prefix):
            nonlocal count, total
            current()
            # scandir avoids an unbounded list allocation for hostile directories.
            with os.scandir(descriptor) as entries:
                for entry in entries:
                    current()
                    count += 1
                    require(count <= 100000, "physical_census_entry_limit")
                    key = prefix+entry.name
                    self._parts(key)
                    info = os.stat(entry.name, dir_fd=descriptor, follow_symlinks=False)
                    require(info.st_dev == self.identity[0], "physical_cross_device")
                    if stat.S_ISDIR(info.st_mode):
                        require(key in directories, "physical_census_unknown_directory")
                        child = os.open(entry.name, os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=descriptor)
                        try:
                            require(self._identity(os.fstat(child)) == self._identity(info), "physical_census_replaced")
                            visit(child,key+"/")
                            require(self._identity(os.stat(entry.name,dir_fd=descriptor,follow_symlinks=False)) == self._identity(info),
                                    "physical_census_replaced")
                        finally:
                            os.close(child)
                        continue
                    require(key in expected and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                            "physical_census_unknown_or_linked_file")
                    declaration = expected[key]
                    require(info.st_size <= declaration["cap"] and total+info.st_size <= 4096*1048576,
                            "physical_census_byte_limit")
                    child = self._open(descriptor, entry.name)
                    try:
                        before = os.fstat(child)
                        require(self._identity(before) == self._identity(info), "physical_census_replaced")
                        length, hasher = 0, hashlib.sha256()
                        while True:
                            current()
                            body = os.read(child,min(65536,declaration["cap"]+1-length))
                            if not body:
                                break
                            length += len(body)
                            require(length <= declaration["cap"], "physical_census_byte_limit")
                            hasher.update(body)
                        after = os.fstat(child)
                        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_nlink) ==
                                (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_nlink) and
                                length == before.st_size, "physical_file_changed")
                        digest = hasher.hexdigest()
                        require(declaration["bytes"] in (None,length) and declaration["sha256"] in (None,digest),
                                "physical_census_file_binding")
                        require(self._identity(os.stat(entry.name,dir_fd=descriptor,follow_symlinks=False)) == self._identity(info),
                                "physical_census_replaced")
                        result[key] = dict(bytes=length,sha256=digest,dev=info.st_dev,ino=info.st_ino)
                        total += length
                    finally:
                        os.close(child)
        visit(self.fd, "")
        require(all(not record["required"] or key in result for key,record in expected.items()),
                "physical_census_required_missing")
        self.check_root()
        return result

    def create_directory(self, key, *, exist_ok=False):
        """One declared private directory; never recursive discovery or repair."""
        require(type(exist_ok) is bool, 'physical_directory_creation_policy')
        parent, name = self._parent(key)
        descriptor = None
        try:
            created = False
            try:
                os.mkdir(name, mode=0o700, dir_fd=parent)
                created = True
            except FileExistsError:
                if not exist_ok:
                    raise
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW,
                                 dir_fd=parent)
            info = os.fstat(descriptor)
            require(info.st_dev == self.identity[0] and info.st_uid == os.geteuid()
                    and stat.S_IMODE(info.st_mode) == 0o700
                    and self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    'physical_private_directory')
            if created:
                os.fsync(descriptor)
                os.fsync(parent)
            self.check_root()
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def write_new(self, target, body, *, cap, failure_cut=None, allow_empty=False):
        """Exclusive bounded private bytes; failed writes remain charged."""
        integer(cap, 1, 1024*1048576)
        require(type(allow_empty) is bool and type(body) is bytes and
                (0 if allow_empty else 1) <= len(body) <= cap, 'physical_new_file_limit')
        parent, name = self._parent(target)
        descriptor = None
        try:
            descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                                 0o600, dir_fd=parent)
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_dev == self.identity[0]
                    and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600,
                    'physical_new_file_identity')
            view = memoryview(body)
            while view:
                count = os.write(descriptor, view[:65536])
                require(count > 0, 'physical_short_write')
                view = view[count:]
            if failure_cut:
                failure_cut('copy')
            os.fsync(descriptor)
            if failure_cut:
                failure_cut('file_sync')
            os.fsync(parent)
            if failure_cut:
                failure_cut('directory_sync')
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    'physical_file_replaced')
            self.check_root()
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def write_new_stream(self, target, stream, *, cap, expected_bytes, expected_sha256, failure_cut=None):
        """Publish an already bounded private spool without materializing it in RAM."""
        integer(cap, 1, 1024*1048576)
        expected_bytes = integer(expected_bytes, 1, cap)
        expected_sha256 = sha(expected_sha256)
        require(hasattr(stream, "read") and hasattr(stream, "seek"), "physical_stream_required")
        stream.seek(0)
        parent, name = self._parent(target)
        descriptor = None
        digest = hashlib.sha256()
        count = 0
        try:
            descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                                 0o600, dir_fd=parent)
            info = os.fstat(descriptor)
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_dev == self.identity[0]
                    and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600,
                    "physical_new_file_identity")
            while True:
                block = stream.read(65536)
                require(type(block) is bytes, "physical_stream_bytes_required")
                if not block:
                    break
                count += len(block)
                require(count <= cap and count <= expected_bytes, "physical_new_file_limit")
                digest.update(block)
                view = memoryview(block)
                while view:
                    written = os.write(descriptor, view)
                    require(written > 0, "physical_short_write")
                    view = view[written:]
            require(count == expected_bytes and digest.hexdigest() == expected_sha256,
                    "physical_new_file_digest")
            if failure_cut:
                failure_cut('copy')
            os.fsync(descriptor)
            if failure_cut:
                failure_cut('file_sync')
            os.fsync(parent)
            if failure_cut:
                failure_cut('directory_sync')
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    'physical_file_replaced')
            self.check_root()
            return dict(bytes=count, sha256=digest.hexdigest())
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def install(self, source, target, *, cap, expected_bytes, expected_sha256, failure_cut=None):
        """Exclusive independent copy, then file fsync, then directory fsync.

        A partially written/existing destination is NEVER unlinked in finally.
        It remains an inconsistent or prepared charged copy for fresh recovery.
        """
        body = self.read(source, cap=cap, expected_bytes=expected_bytes, expected_sha256=expected_sha256)
        self.write_new(target, body, cap=cap, failure_cut=failure_cut)

    def move_project_directory(self, owner_id, project_id, lane, *, reverse=False):
        """Original DELETE's fixed directory rename, no replace and both fsyncs.

        Caller holds global exclusive and original worker exclusion. Linux's
        loaded distro libc must export renameat2; no weaker overwrite fallback.
        Failed barriers preserve the recorded original-or-trash partition.
        """
        import ctypes
        from app.physical_contract import uuid
        uuid(owner_id); uuid(project_id)
        require(lane in ('projects','derived') and type(reverse) is bool,'physical_project_move')
        original=f'{lane}/{owner_id}/{project_id}'
        trash=f".deleting/{owner_id}--{project_id}"+('--derived' if lane=='derived' else '')
        self.check_root()
        try:
            os.mkdir('.deleting',mode=0o700,dir_fd=self.fd)
            os.fsync(self.fd)
        except FileExistsError:
            pass
        source,target=(trash,original) if reverse else (original,trash)
        source_parent,source_name=self._parent(source)
        target_parent=None; descriptor=None
        try:
            target_parent,target_name=self._parent(target)
            descriptor=os.open(source_name,os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC|os.O_NOFOLLOW,dir_fd=source_parent)
            info=os.fstat(descriptor)
            require(info.st_dev==self.identity[0] and stat.S_ISDIR(info.st_mode),'physical_project_move_identity')
            library=ctypes.CDLL(None,use_errno=True)
            rename=getattr(library,'renameat2',None)
            require(rename is not None,'physical_project_noreplace_unavailable')
            rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
            rename.restype=ctypes.c_int
            require(self._identity(os.stat(source_name,dir_fd=source_parent,follow_symlinks=False))==self._identity(info),
                    'physical_project_move_replaced')
            if rename(source_parent,os.fsencode(source_name),target_parent,os.fsencode(target_name),1)!=0:
                error=ctypes.get_errno()
                raise OSError(error,os.strerror(error))
            require(self._identity(os.stat(target_name,dir_fd=target_parent,follow_symlinks=False))==self._identity(info),
                    'physical_project_move_replaced')
            os.fsync(source_parent); os.fsync(target_parent)
            self.check_root()
        finally:
            if descriptor is not None: os.close(descriptor)
            if target_parent is not None: os.close(target_parent)
            os.close(source_parent)

    def remove(self, key, *, cap, expected_bytes, expected_sha256, failure_cut=None):
        """Delete exactly one verified ordinary file and sync its directory.

        Absence before this operation is a refusal, NOT a removal receipt. If
        directory fsync/SQL acknowledgement is uncertain, retain the charge.
        """
        parent, name = self._parent(key)
        descriptor = None
        try:
            descriptor = self._open(parent, name)
            body, digest, info = self._read(descriptor, cap)
            integer(expected_bytes, 0, cap)
            sha(expected_sha256)
            require(len(body) == expected_bytes and digest == expected_sha256, "physical_remove_identity")
            require(self._identity(os.stat(name, dir_fd=parent, follow_symlinks=False)) == self._identity(info),
                    "physical_file_replaced")
            os.unlink(name, dir_fd=parent)
            if failure_cut:
                failure_cut("unlink")
            os.fsync(parent)
            if failure_cut:
                failure_cut("directory_sync")
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(parent)

    def close(self):
        if self.fd is not None:
            for descriptor in reversed(self.descriptors):
                os.close(descriptor)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

"""Build a PFS0 container from existing archives, without decrypting them."""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import shutil
import stat
import struct
import tempfile

CHUNK = 8 * 1024 * 1024
HEADER = struct.Struct("<4sIII")
ENTRY = struct.Struct("<QQII")
EXTENSIONS = {".nca", ".tik", ".cert"}


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Record:
    path: Path
    offset: int
    size: int
    mtime: int


def directory_files(directory):
    return sorted(p for p in Path(directory).iterdir()
                  if p.is_file() and p.suffix.lower() in EXTENSIONS)


def plan(paths):
    paths = sorted((Path(p).absolute() for p in paths),
                   key=lambda p: p.name.casefold())
    if not paths or len(paths) > 10000:
        raise ValueError("Select between 1 and 10,000 archive files.")
    if not any(p.suffix.lower() == ".nca" for p in paths):
        raise ValueError("Select at least one NCA file.")
    names, entries, records, seen = bytearray(), bytearray(), [], set()
    offset = 0
    for p in paths:
        if p.suffix.lower() not in EXTENSIONS or p.is_symlink():
            raise ValueError(f"Unsupported input: {p.name}")
        info = p.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
            raise ValueError(f"Not a nonempty regular file: {p.name}")
        key = p.name.casefold()
        if key in seen:
            raise ValueError(f"Duplicate archive filename: {p.name}")
        seen.add(key)
        name = p.name.encode("utf-8")
        if len(name) > 255 or any(c in name for c in (b"\0", b"/", b"\\")):
            raise ValueError(f"Invalid archive name: {p.name}")
        entries.extend(ENTRY.pack(offset, info.st_size, len(names), 0))
        names.extend(name + b"\0")
        records.append(Record(p, offset, info.st_size, info.st_mtime_ns))
        offset += info.st_size
    names.extend(b"\0" * (-(HEADER.size + len(entries) + len(names)) % 16))
    header = HEADER.pack(b"PFS0", len(records), len(names), 0) + entries + names
    return header, records, offset


def warnings(records):
    count = sum(r.path.name.lower().endswith(".cnmt.nca") for r in records)
    if count == 0:
        return "No .cnmt.nca metadata selected. This package may not be launchable."
    if count > 1:
        return "Multiple metadata archives selected. Make sure the content belongs together."
    return ""


def _unchanged(record):
    info = record.path.stat()
    if info.st_size != record.size or info.st_mtime_ns != record.mtime:
        raise OSError(f"Input changed: {record.path.name}")


def pack(paths, output, progress=None, cancelled=None):
    """Pack and verify payload hashes. Never overwrite input or output."""
    header, records, payload = plan(paths)
    output = Path(output).absolute()
    if output.suffix.lower() != ".nsp":
        raise ValueError("Output must have an .nsp extension.")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    if not output.parent.is_dir():
        raise ValueError("Output directory does not exist.")
    if shutil.disk_usage(output.parent).free < len(header) + payload:
        raise OSError("Insufficient free space.")
    total, completed = 2 * payload, 0
    temp = None

    def check_cancel():
        if cancelled is not None and cancelled():
            raise Cancelled("Cancelled. No final package was created.")

    def transfer(src, size, phase, name, dst=None):
        nonlocal completed
        digest = hashlib.sha256()
        remaining = size
        while remaining:
            check_cancel()
            block = src.read(min(CHUNK, remaining))
            if not block:
                raise OSError(f"Unexpected end of file: {name}")
            if dst is not None:
                dst.write(block)
            digest.update(block)
            remaining -= len(block)
            completed += len(block)
            if progress:
                progress(phase, name, completed, total)
        return digest.digest()

    try:
        check_cancel()
        hashes = []
        with tempfile.NamedTemporaryFile(mode="wb", dir=output.parent,
                                         prefix=".nsp-", suffix=".partial",
                                         delete=False) as dst:
            temp = Path(dst.name)
            dst.write(header)
            for record in records:
                _unchanged(record)
                with record.path.open("rb") as src:
                    hashes.append(transfer(src, record.size, "Packing",
                                           record.path.name, dst))
                    if src.read(1):
                        raise OSError(f"Input grew: {record.path.name}")
                _unchanged(record)
            dst.flush()
            os.fsync(dst.fileno())
        with temp.open("rb") as src:
            if src.read(len(header)) != header:
                raise OSError("PFS0 header verification failed.")
            for record, expected in zip(records, hashes):
                src.seek(len(header) + record.offset)
                if transfer(src, record.size, "Verifying",
                            record.path.name) != expected:
                    raise OSError(f"SHA-256 mismatch: {record.path.name}")
            if temp.stat().st_size != len(header) + payload:
                raise OSError("Package size mismatch.")
        check_cancel()
        if os.name == "nt":
            temp.rename(output)  # Windows refuses to replace existing files.
        else:
            os.link(temp, output)  # Atomic no-overwrite publication.
            temp.unlink()
        temp = None
        return output
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

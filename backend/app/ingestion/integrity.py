from __future__ import annotations

import hashlib
import os
import stat
import zipfile
import zlib
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

from app.ingestion.models import (
    IntegrityVerificationError,
    UnsafeArchivePathError,
    ZipInspectionResult,
)

DEFAULT_CHUNK_SIZE = 1024 * 1024  # 1 MiB


def normalize_checksum(checksum_value: str) -> str:
    value = checksum_value.strip().lower()
    if ":" in value:
        prefix, digest = value.split(":", 1)
        if prefix in {"md5", "sha256", "sha1"}:
            return digest.strip()
    return value


def compute_file_hashes(path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> tuple[str, str, int]:
    """Stream-compute (sha256_hex, md5_hex, size_bytes) without loading file into memory."""
    if not path.is_file():
        raise IntegrityVerificationError(f"Cannot hash missing or non-regular file: {path}")

    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    total_bytes = 0

    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
            md5.update(chunk)
            total_bytes += len(chunk)

    return sha256.hexdigest(), md5.hexdigest(), total_bytes


def verify_file_integrity(
    path: Path,
    expected_bytes: int | None = None,
    checksum_type: str | None = None,
    checksum_value: str | None = None,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> dict[str, Any]:
    """Verify file existence, exact byte length, and optional MD5/SHA-256 digest."""
    if not path.is_file():
        raise IntegrityVerificationError(f"File does not exist or is not a file: {path}")

    sha256_hex, md5_hex, actual_bytes = compute_file_hashes(path, chunk_size=chunk_size)

    if expected_bytes is not None and actual_bytes != expected_bytes:
        raise IntegrityVerificationError(
            f"Byte-size mismatch for {path.name}: expected {expected_bytes} B, got {actual_bytes} B"
        )

    if checksum_type and checksum_value:
        algo = checksum_type.strip().lower()
        expected_digest = normalize_checksum(checksum_value)
        if algo == "md5":
            actual_digest = md5_hex
        elif algo == "sha256":
            actual_digest = sha256_hex
        else:
            raise IntegrityVerificationError(f"Unsupported checksum algorithm: {checksum_type}")

        if actual_digest != expected_digest:
            raise IntegrityVerificationError(
                f"{algo.upper()} mismatch for {path.name}: expected {expected_digest}, got {actual_digest}"
            )

    return {
        "actual_bytes": actual_bytes,
        "sha256": sha256_hex,
        "md5": md5_hex,
        "verified": True,
    }


def _is_zip_symlink(zinfo: zipfile.ZipInfo) -> bool:
    unix_mode = (zinfo.external_attr >> 16) & 0o170000
    return unix_mode == stat.S_IFLNK


def validate_archive_member_path(member_name: str, dest_dir: Path) -> Path:
    """Validate an archive entry path against Zip-Slip / traversal / drive-letter escapes."""
    if not member_name or "\x00" in member_name:
        raise UnsafeArchivePathError(f"Invalid archive member name: {member_name!r}")

    normalized_slashes = member_name.replace("\\", "/")
    if normalized_slashes.startswith("/") or member_name.startswith("\\"):
        raise UnsafeArchivePathError(f"Absolute archive member path rejected: {member_name!r}")

    win_path = PureWindowsPath(member_name)
    if win_path.drive or win_path.is_absolute():
        raise UnsafeArchivePathError(f"Drive-qualified or absolute archive path rejected: {member_name!r}")

    posix_path = PurePosixPath(normalized_slashes)
    if posix_path.is_absolute() or any(part == ".." for part in posix_path.parts):
        raise UnsafeArchivePathError(f"Path traversal component rejected in archive member: {member_name!r}")

    clean_parts = [part for part in posix_path.parts if part not in ("", ".")]
    resolved_root = dest_dir.resolve()
    target = resolved_root.joinpath(*clean_parts).resolve() if clean_parts else resolved_root

    if not target.is_relative_to(resolved_root):
        raise UnsafeArchivePathError(
            f"Archive member {member_name!r} resolves outside target directory {resolved_root}"
        )

    return target


def inspect_zip_archive(
    zip_path: Path,
    dest_dir: Path | None = None,
    max_sample_members: int = 20,
    run_testzip: bool = True,
) -> ZipInspectionResult:
    """Inspect ZIP central directory, path safety, and optionally CRC integrity."""
    if not zip_path.is_file():
        return ZipInspectionResult(
            archive_path=str(zip_path),
            is_valid_zip=False,
            error=f"ZIP file not found: {zip_path}",
        )

    check_root = dest_dir if dest_dir is not None else zip_path.parent
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            member_count = len(infos)
            total_uncompressed = sum(info.file_size for info in infos)
            total_compressed = sum(info.compress_size for info in infos)
            sample_members = [info.filename for info in infos[:max_sample_members]]

            unsafe_members: list[str] = []
            for info in infos:
                if _is_zip_symlink(info):
                    unsafe_members.append(info.filename)
                    continue
                try:
                    validate_archive_member_path(info.filename, check_root)
                except UnsafeArchivePathError:
                    unsafe_members.append(info.filename)

            corrupt_member: str | None = None
            if run_testzip and not unsafe_members:
                try:
                    corrupt_member = zf.testzip()
                except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as exc:
                    return ZipInspectionResult(
                        archive_path=str(zip_path),
                        is_valid_zip=False,
                        member_count=member_count,
                        total_uncompressed_bytes=total_uncompressed,
                        total_compressed_bytes=total_compressed,
                        sample_members=sample_members,
                        unsafe_members=unsafe_members,
                        error=f"ZIP CRC/stream error: {exc}",
                    )

            is_valid = (corrupt_member is None) and (len(unsafe_members) == 0)
            error_msg: str | None = None
            if unsafe_members:
                error_msg = f"Unsafe archive paths detected: {unsafe_members[:5]}"
            elif corrupt_member is not None:
                error_msg = f"Corrupt ZIP member detected by CRC check: {corrupt_member}"

            return ZipInspectionResult(
                archive_path=str(zip_path),
                is_valid_zip=is_valid,
                member_count=member_count,
                total_uncompressed_bytes=total_uncompressed,
                total_compressed_bytes=total_compressed,
                sample_members=sample_members,
                corrupt_member=corrupt_member,
                unsafe_members=unsafe_members,
                error=error_msg,
            )
    except (zipfile.BadZipFile, OSError, EOFError, zlib.error) as exc:
        return ZipInspectionResult(
            archive_path=str(zip_path),
            is_valid_zip=False,
            error=f"Invalid ZIP archive: {exc}",
        )


def safe_extract_zip(
    zip_path: Path,
    dest_dir: Path,
    overwrite: bool = False,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> list[Path]:
    """Validate all ZIP entries for Zip-Slip/symlinks/CRC before streaming extraction."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted_paths: list[Path] = []

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = zf.infolist()
            validated: list[tuple[zipfile.ZipInfo, Path]] = []

            for info in infos:
                if _is_zip_symlink(info):
                    raise UnsafeArchivePathError(f"Symlink entry rejected in ZIP archive: {info.filename!r}")
                target_path = validate_archive_member_path(info.filename, dest_dir)
                validated.append((info, target_path))

            corrupt_member = zf.testzip()
            if corrupt_member is not None:
                raise IntegrityVerificationError(
                    f"Refusing to extract corrupt ZIP member {corrupt_member!r} from {zip_path.name}"
                )

            for info, target_path in validated:
                if info.is_dir():
                    target_path.mkdir(parents=True, exist_ok=True)
                    continue

                target_path.parent.mkdir(parents=True, exist_ok=True)
                if target_path.exists() and not overwrite:
                    extracted_paths.append(target_path)
                    continue

                tmp_path = target_path.with_name(f".{target_path.name}.extract.tmp")
                with zf.open(info, "r") as src, tmp_path.open("wb") as dst:
                    while True:
                        chunk = src.read(chunk_size)
                        if not chunk:
                            break
                        dst.write(chunk)
                os.replace(tmp_path, target_path)
                extracted_paths.append(target_path)
    except (zipfile.BadZipFile, zlib.error, EOFError) as exc:
        raise IntegrityVerificationError(f"Failed to extract ZIP archive {zip_path.name}: {exc}") from exc

    return extracted_paths

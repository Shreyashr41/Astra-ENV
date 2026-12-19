from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


class DatasetId(StrEnum):
    ESA = "esa"
    OPS_SAT_AD = "ops_sat_ad"
    NASA_SMAP_MSL = "nasa_smap_msl"


class ArtifactStatus(StrEnum):
    NOT_DOWNLOADED = "not_downloaded"
    REMOTE_ONLY = "remote_only"
    PARTIAL = "partial"
    DOWNLOADED = "downloaded"
    VERIFIED = "verified"
    CORRUPTED = "corrupted"
    MISSING = "missing"


class IngestionError(Exception):
    """Base exception for all dataset acquisition pipeline errors."""


class DiscoveryError(IngestionError):
    """Raised when remote dataset metadata discovery fails."""


class RateLimitError(IngestionError):
    """Raised when an upstream API rate-limits requests."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class DownloadError(IngestionError):
    """Raised when an HTTP streaming download fails."""


class ResumeMismatchError(DownloadError):
    """Raised when an HTTP range resume response is inconsistent with local partial state."""


class InsufficientDiskSpaceError(IngestionError):
    """Raised when available disk space is below the required safety margin."""


class IntegrityVerificationError(IngestionError):
    """Raised when file size, cryptographic checksum, or archive integrity fails."""


class UnsafeArchivePathError(IntegrityVerificationError):
    """Raised when an archive contains path-traversal or unsafe symlink entries."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RemoteArtifact(BaseModel):
    dataset_id: DatasetId
    name: str
    download_url: str
    expected_bytes: int | None = None
    checksum_type: Literal["md5", "sha256"] | None = None
    checksum_value: str | None = None
    etag: str | None = None
    content_type: str | None = None
    source_kind: str = "unknown"
    optional: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetDiscoveryResult(BaseModel):
    dataset_id: DatasetId
    title: str
    source_url: str
    license: str | None = None
    total_expected_bytes: int | None = None
    artifacts: list[RemoteArtifact] = Field(default_factory=list)
    discovered_at: datetime = Field(default_factory=utc_now)
    notes: list[str] = Field(default_factory=list)
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class DownloadedArtifactRecord(BaseModel):
    dataset_id: DatasetId
    name: str
    local_path: str
    download_url: str
    expected_bytes: int | None = None
    actual_bytes: int = 0
    sha256: str | None = None
    md5: str | None = None
    expected_checksum_type: Literal["md5", "sha256"] | None = None
    expected_checksum_value: str | None = None
    etag: str | None = None
    status: ArtifactStatus = ArtifactStatus.NOT_DOWNLOADED
    verified: bool = False
    resumed: bool = False
    skipped_existing: bool = False
    downloaded_at: datetime | None = None
    error: str | None = None


class DatasetManifestEntry(BaseModel):
    dataset_id: DatasetId
    title: str
    source_url: str
    license: str | None = None
    status: ArtifactStatus = ArtifactStatus.NOT_DOWNLOADED
    expected_total_bytes: int | None = None
    downloaded_bytes: int = 0
    last_discovered_at: datetime | None = None
    last_updated_at: datetime | None = None
    artifacts: list[DownloadedArtifactRecord] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class DatasetManifest(BaseModel):
    schema_version: str = "1.0.0"
    generated_at: datetime = Field(default_factory=utc_now)
    project_root: str | None = None
    datasets: dict[DatasetId, DatasetManifestEntry] = Field(default_factory=dict)


class ZipInspectionResult(BaseModel):
    archive_path: str
    is_valid_zip: bool
    member_count: int = 0
    total_uncompressed_bytes: int = 0
    total_compressed_bytes: int = 0
    sample_members: list[str] = Field(default_factory=list)
    corrupt_member: str | None = None
    unsafe_members: list[str] = Field(default_factory=list)
    error: str | None = None


class LocalFileSummary(BaseModel):
    name: str
    relative_path: str
    size_bytes: int
    is_partial: bool = False
    has_part_meta: bool = False
    sha256: str | None = None
    md5: str | None = None
    csv_headers: list[str] | None = None
    csv_row_count: int | None = None
    zip_inspection: ZipInspectionResult | None = None
    manifest_match: str = "untracked"
    status: ArtifactStatus = ArtifactStatus.DOWNLOADED
    notes: list[str] = Field(default_factory=list)


class DatasetInventoryEntry(BaseModel):
    dataset_id: DatasetId
    directory: str
    status: ArtifactStatus = ArtifactStatus.NOT_DOWNLOADED
    file_count: int = 0
    partial_count: int = 0
    total_bytes: int = 0
    files: list[LocalFileSummary] = Field(default_factory=list)
    missing_expected_artifacts: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class InventoryReport(BaseModel):
    generated_at: datetime = Field(default_factory=utc_now)
    raw_root: str
    manifest_path: str
    datasets: dict[DatasetId, DatasetInventoryEntry] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)


class FileInventoryEntry(BaseModel):
    name: str
    relative_path: str
    size_bytes: int
    human_size: str
    extension: str
    format: str
    is_empty: bool


class DirectoryInventory(BaseModel):
    root: str
    file_count: int
    total_bytes: int
    human_size: str
    empty_file_count: int
    non_empty_file_count: int
    format_counts: dict[str, int] = Field(default_factory=dict)
    extension_counts: dict[str, int] = Field(default_factory=dict)
    files: list[FileInventoryEntry] = Field(default_factory=list)


class ColumnSchema(BaseModel):
    name: str
    dtype: str
    null_count: int = 0
    role: str = "metadata"
    distinct_count: int | None = None


class CSVInspectionResult(BaseModel):
    path: str
    relative_path: str
    format: str = "csv"
    column_count: int
    columns: list[str]
    dtypes: dict[str, str] = Field(default_factory=dict)
    null_counts: dict[str, int] = Field(default_factory=dict)
    row_count: int
    column_roles: dict[str, str] = Field(default_factory=dict)
    min_timestamp: str | None = None
    max_timestamp: str | None = None
    distinct_channels: list[str] = Field(default_factory=list)
    distinct_segments: list[int | str] = Field(default_factory=list)


class ParquetInspectionResult(BaseModel):
    path: str
    relative_path: str
    format: str = "parquet"
    num_rows: int
    num_row_groups: int
    column_names: list[str]
    dtypes: dict[str, str] = Field(default_factory=dict)
    schema_arrow: str


class JSONInspectionResult(BaseModel):
    path: str
    relative_path: str
    format: str = "json"
    top_level_type: str
    top_level_keys: list[str] = Field(default_factory=list)
    nested_key_types: dict[str, str] = Field(default_factory=dict)
    record_count: int | None = None
    truncated: bool = False


class NumpyHeaderResult(BaseModel):
    path: str
    relative_path: str
    format: str = "npy"
    shape: tuple[int, ...]
    dtype: str
    row_count: int | None = None
    column_count: int | None = None
    fortran_order: bool = False


class NumpyLabelInspection(BaseModel):
    path: str
    relative_path: str
    record_count: int
    column_count: int
    columns: list[str]
    dtypes: dict[str, str] = Field(default_factory=dict)
    duplicate_chan_ids: dict[str, int] = Field(default_factory=dict)
    unlabeled_chan_ids: list[str] = Field(default_factory=list)
    labeled_chan_ids: list[str] = Field(default_factory=list)


class ZippedDataFrameResult(BaseModel):
    archive_path: str
    relative_path: str
    member_count: int
    sample_members: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    dtypes: dict[str, str] = Field(default_factory=dict)
    row_count: int | None = None
    column_roles: dict[str, str] = Field(default_factory=dict)
    index_type: str | None = None
    index_tz: str | None = None
    min_ts: str | None = None
    max_ts: str | None = None
    is_monotonic_increasing: bool | None = None
    duplicate_timestamps: int | None = None
    null_counts: dict[str, int] = Field(default_factory=dict)
    numeric_columns: list[str] = Field(default_factory=list)
    categorical_columns: list[str] = Field(default_factory=list)
    unsafe_members: list[str] = Field(default_factory=list)

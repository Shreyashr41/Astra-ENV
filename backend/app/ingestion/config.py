from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.ingestion.models import DatasetId, DiscoveryError, IngestionError

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[3]


def redact_url(url: str) -> str:
    """Strip query parameters and fragments so signed URLs/tokens never appear in logs."""
    parts = urlsplit(url)
    if not parts.scheme and not parts.netloc:
        return url.split("?", 1)[0].split("#", 1)[0]
    sanitized = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
    if parts.query:
        return f"{sanitized}?<redacted>"
    return sanitized


def validate_https_url(
    url: str,
    error_cls: type[IngestionError] = DiscoveryError,
) -> str:
    """Ensure a URL uses the https scheme and includes a non-empty host."""
    if not isinstance(url, str) or not url.strip():
        raise error_cls("Invalid URL: empty or non-string URL rejected; only HTTPS URLs are permitted.")
    if url != url.strip():
        raise error_cls(
            f"Invalid URL with leading or trailing whitespace rejected ({redact_url(url)}); only HTTPS URLs are permitted."
        )
    parts = urlsplit(url)
    if parts.scheme.lower() != "https" or not parts.netloc:
        raise error_cls(
            f"Non-HTTPS or invalid URL rejected ({redact_url(url)}); only HTTPS URLs with a valid host are permitted."
        )
    return url


def suppress_httpx_info_logging() -> None:
    """Prevent httpx/httpcore from logging full unredacted signed redirect URLs at INFO level."""
    for logger_name in ("httpx", "httpcore"):
        third_party_logger = logging.getLogger(logger_name)
        if third_party_logger.level == logging.NOTSET or third_party_logger.level < logging.WARNING:
            third_party_logger.setLevel(logging.WARNING)


def get_acquisition_logger(name: str = "astra.ingestion") -> logging.Logger:
    suppress_httpx_info_logging()

    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


class IngestionSettings(BaseSettings):
    project_root: Path = DEFAULT_PROJECT_ROOT
    data_dir: Path | None = None
    raw_dir: Path | None = None
    esa_local_dir: Path | None = None
    manifest_json_path: Path | None = None
    manifest_md_path: Path | None = None

    chunk_size_bytes: int = 1024 * 1024  # 1 MiB
    connect_timeout_seconds: float = 15.0
    read_timeout_seconds: float = 60.0
    max_retries: int = 4
    retry_backoff_base_seconds: float = 1.0
    retry_backoff_max_seconds: float = 30.0
    disk_space_margin: float = 1.15
    large_download_threshold_bytes: int = 1024 * 1024 * 1024  # 1 GiB

    github_token: str | None = None
    user_agent: str = "ASTRA-Dataset-Acquisition/0.1.0 (+https://github.com/Shreyashr41/Astra-ENV)"

    model_config = SettingsConfigDict(
        env_prefix="ASTRA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_data_dir(self) -> Path:
        return self.data_dir if self.data_dir is not None else self.project_root / "data"

    @property
    def resolved_raw_dir(self) -> Path:
        return self.raw_dir if self.raw_dir is not None else self.resolved_data_dir / "raw"

    @property
    def resolved_esa_local_dir(self) -> Path | None:
        if self.esa_local_dir is not None:
            return self.esa_local_dir
        candidate = self.resolved_data_dir / "ESA-Mission1"
        return candidate if candidate.is_dir() else None

    @property
    def resolved_manifest_json_path(self) -> Path:
        return (
            self.manifest_json_path
            if self.manifest_json_path is not None
            else self.resolved_data_dir / "dataset_manifest.json"
        )

    @property
    def resolved_manifest_md_path(self) -> Path:
        return (
            self.manifest_md_path
            if self.manifest_md_path is not None
            else self.resolved_data_dir / "DATASET_MANIFEST.md"
        )

    def dataset_raw_dir(self, dataset_id: DatasetId) -> Path:
        return self.resolved_raw_dir / dataset_id.value

    def http_timeout(self) -> dict[str, float]:
        return {
            "connect": self.connect_timeout_seconds,
            "read": self.read_timeout_seconds,
            "write": self.read_timeout_seconds,
            "pool": self.connect_timeout_seconds,
        }


@dataclass(frozen=True, slots=True)
class DatasetSpec:
    dataset_id: DatasetId
    title: str
    source_url: str
    fallback_license: str
    zenodo_record_id: str | None = None
    license_url: str | None = None
    github_repos: tuple[str, ...] = field(default_factory=tuple)
    github_owner: str | None = None
    github_repo: str | None = None
    github_branch: str = "main"
    kaggle_owner: str | None = None
    kaggle_dataset: str | None = None
    default_notes: tuple[str, ...] = field(default_factory=tuple)


DATASET_SPECS: dict[DatasetId, DatasetSpec] = {
    DatasetId.ESA: DatasetSpec(
        dataset_id=DatasetId.ESA,
        title="ESA Anomaly Dataset (ESA-ADB)",
        source_url="https://zenodo.org/records/12528696",
        fallback_license="CC-BY-3.0-IGO",
        zenodo_record_id="12528696",
        license_url="https://raw.githubusercontent.com/esa/anomaly-dataset/main/LICENSE",
        github_repos=("esa/anomaly-dataset", "kplabs-pl/ESA-ADB"),
        default_notes=(
            "Zenodo record metadata has license=null; fallback license CC-BY-3.0-IGO from esa/anomaly-dataset.",
            "Benchmark reference repository: https://github.com/kplabs-pl/ESA-ADB (MIT).",
        ),
    ),
    DatasetId.OPS_SAT_AD: DatasetSpec(
        dataset_id=DatasetId.OPS_SAT_AD,
        title="OPS-SAT-AD Spacecraft Telemetry Anomaly Dataset",
        source_url="https://zenodo.org/records/12588359",
        fallback_license="CC-BY-4.0",
        zenodo_record_id="12588359",
        license_url="https://raw.githubusercontent.com/kplabs-pl/OPS-SAT-AD/main/LICENSE",
        github_repos=("kplabs-pl/OPS-SAT-AD",),
        default_notes=(
            "Zenodo HEAD on CSVs may omit Content-Length; rely on Zenodo record JSON for expected_bytes/md5 and send Accept-Encoding: identity.",
            "GitHub repo kplabs-pl/OPS-SAT-AD hosts benchmark/loader code (MIT) and redirects data downloads to Zenodo.",
        ),
    ),
    DatasetId.NASA_SMAP_MSL: DatasetSpec(
        dataset_id=DatasetId.NASA_SMAP_MSL,
        title="NASA SMAP & MSL Spacecraft Telemetry Anomaly Dataset (Telemanom)",
        source_url="https://www.kaggle.com/datasets/patrickfleith/nasa-anomaly-detection-dataset-smap-msl",
        fallback_license="Caltech/JPL BSD-style / Apache-2.0",
        license_url="https://raw.githubusercontent.com/khundman/telemanom/master/LICENSE.txt",
        github_repos=("khundman/telemanom",),
        github_owner="khundman",
        github_repo="telemanom",
        github_branch="master",
        kaggle_owner="patrickfleith",
        kaggle_dataset="nasa-anomaly-detection-dataset-smap-msl",
        default_notes=(
            "Original khundman/telemanom S3 links return 403; active telemetry archive mirror is Kaggle patrickfleith/nasa-anomaly-detection-dataset-smap-msl.",
            "labeled_anomalies.csv from khundman/telemanom contains a duplicate P-2 chan_id row; never collapse rows by chan_id dict key.",
        ),
    ),
}

from __future__ import annotations

import logging
import time
from collections.abc import Callable

import httpx

from app.ingestion.config import IngestionSettings, validate_https_url
from app.ingestion.models import DatasetId
from app.ingestion.sources.base import (
    DatasetSourceAdapter,
    HTMLMetadataParser,
    probe_download_headers,
    request_with_retry,
)
from app.ingestion.sources.github import GitHubSourceAdapter
from app.ingestion.sources.nasa import NasaTelemanomSourceAdapter
from app.ingestion.sources.zenodo import ZenodoSourceAdapter


def create_source_adapter(
    dataset_id: DatasetId,
    settings: IngestionSettings | None = None,
    client: httpx.Client | None = None,
    logger: logging.Logger | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> DatasetSourceAdapter:
    if dataset_id in (DatasetId.ESA, DatasetId.OPS_SAT_AD):
        return ZenodoSourceAdapter(
            dataset_id=dataset_id,
            settings=settings,
            client=client,
            logger=logger,
            sleep_fn=sleep_fn,
        )
    if dataset_id == DatasetId.NASA_SMAP_MSL:
        return NasaTelemanomSourceAdapter(
            settings=settings,
            client=client,
            logger=logger,
            sleep_fn=sleep_fn,
        )
    raise ValueError(f"Unsupported dataset_id: {dataset_id}")


__all__ = [
    "DatasetSourceAdapter",
    "GitHubSourceAdapter",
    "HTMLMetadataParser",
    "NasaTelemanomSourceAdapter",
    "ZenodoSourceAdapter",
    "create_source_adapter",
    "probe_download_headers",
    "request_with_retry",
    "validate_https_url",
]

"""Shared functions: download files safely and record what was downloaded."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

CHUNK_BYTES = 1024 * 1024
MAX_ATTEMPTS = 5
TIMEOUT_SECONDS = (15, 60)  # (connect, wait for data)
TRUSTED_HOSTS = {"ookla-open-data.s3.amazonaws.com", "www.geoboundaries.org", "naciscdn.org"}


class SourceNotFound(Exception):
    """The file is not available at the source yet (HTTP 403/404)."""


def check_source(url: str) -> None:
    """Accept only HTTPS addresses of the known data sources."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in TRUSTED_HOSTS:
        raise ValueError(f"not a trusted data source: {url}")


def remote_info(url: str) -> dict:
    """Get the size and ETag from the source without downloading the file."""
    check_source(url)
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.head(url, timeout=TIMEOUT_SECONDS, allow_redirects=True)
            check_source(response.url)
            if response.status_code in (403, 404):
                raise SourceNotFound(f"HTTP {response.status_code}: {url}")
            response.raise_for_status()
            size = response.headers.get("Content-Length")
            return {"size": int(size) if size else None, "etag": response.headers.get("ETag")}
        except requests.RequestException as error:
            if attempt == MAX_ATTEMPTS:
                raise
            _wait(attempt, error)
    raise AssertionError("unreachable")


def download(url: str, target: Path, info: dict) -> None:
    """Download to a .part file first, then rename it once the size is right.

    If the connection drops, the next attempt continues from the last byte.
    """
    check_source(url)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    part.unlink(missing_ok=True)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            _fetch(url, part, info)
            break
        except (OSError, requests.RequestException) as error:
            if attempt == MAX_ATTEMPTS:
                raise
            _wait(attempt, error)
    part.replace(target)


def _fetch(url: str, part: Path, info: dict) -> None:
    offset = part.stat().st_size if part.exists() else 0
    headers = {"Accept-Encoding": "identity"}
    if offset and info["etag"]:
        headers |= {"Range": f"bytes={offset}-", "If-Range": info["etag"]}

    with requests.get(url, headers=headers, stream=True, timeout=TIMEOUT_SECONDS) as response:
        response.raise_for_status()
        check_source(response.url)
        resumed = response.status_code == 206
        with part.open("ab" if resumed else "wb") as file:
            for chunk in response.iter_content(CHUNK_BYTES):
                file.write(chunk)

    size = part.stat().st_size
    if info["size"] is not None and size != info["size"]:
        if size > info["size"]:
            part.unlink()
        raise OSError(f"got {size:,} bytes, expected {info['size']:,} bytes")


def _wait(attempt: int, error: Exception) -> None:
    seconds = 2**attempt
    print(f"  attempt {attempt} failed ({error}); trying again in {seconds} seconds", flush=True)
    time.sleep(seconds)


def meta_path(target: Path) -> Path:
    return target.with_name(target.name + ".meta.json")


def is_current(target: Path, info: dict) -> bool:
    """True if the local file was verified and the source has not changed."""
    meta_file = meta_path(target)
    if not target.is_file() or not meta_file.is_file():
        return False
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    return meta["etag"] == info["etag"] and meta["size"] == target.stat().st_size


def write_meta(target: Path, url: str, info: dict, **extra) -> dict:
    meta = {
        "url": url,
        "size": target.stat().st_size,
        "etag": info["etag"],
        "downloaded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        **extra,
    }
    meta_path(target).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta

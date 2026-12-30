import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ingestion import download, download_ookla

URL = f"{download_ookla.BASE_URL}/file.parquet"


class FakeResponse:
    """Answers like a server that supports resuming a download."""

    url = URL

    def __init__(self, body: bytes, headers: dict, drop_after: int | None = None):
        start = int(headers["Range"].removeprefix("bytes=").rstrip("-")) if "Range" in headers else 0
        self.status_code = 206 if start else 200
        self.body = body[start:drop_after]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, _):
        yield self.body


@pytest.mark.parametrize(
    "url",
    [
        "http://www.geoboundaries.org/data.geojson",
        "https://example.com/data.geojson",
        "https://www.geoboundaries.org.example.com/data.geojson",
        "file:///etc/passwd",
    ],
)
def test_unknown_sources_are_rejected(url):
    with pytest.raises(ValueError, match="not a trusted data source"):
        download.check_source(url)


def test_download_continues_after_a_dropped_connection(tmp_path, monkeypatch):
    body = b"0123456789"
    requested = []

    def fake_get(url, headers, **_):
        requested.append(headers.get("Range"))
        return FakeResponse(body, headers, drop_after=4 if len(requested) == 1 else None)

    monkeypatch.setattr(download.requests, "get", fake_get)
    monkeypatch.setattr(download.time, "sleep", lambda _: None)

    target = tmp_path / "file.parquet"
    download.download(URL, target, {"size": len(body), "etag": "abc"})

    assert target.read_bytes() == body
    assert requested == [None, "bytes=4-"]


def test_file_is_downloaded_again_when_the_source_changes(tmp_path):
    target = tmp_path / "file.parquet"
    target.write_bytes(b"data")
    download.write_meta(target, URL, {"etag": "old"})

    assert download.is_current(target, {"etag": "old"})
    assert not download.is_current(target, {"etag": "new"})


def test_path_matches_the_ookla_folder_layout():
    assert download_ookla.relative_path("mobile", 2026, 3) == (
        "type=mobile/year=2026/quarter=3/2026-07-01_performance_mobile_tiles.parquet"
    )


def test_duplicate_tiles_are_rejected(tmp_path):
    columns = {name: [1, 1] for name in download_ookla.REQUIRED_COLUMNS} | {"quadkey": ["0123", "0123"]}
    path = tmp_path / "tiles.parquet"
    pq.write_table(pa.table(columns), path)

    with pytest.raises(ValueError, match="1 duplicate quadkeys"):
        download_ookla.verify(path)

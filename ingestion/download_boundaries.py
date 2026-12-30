"""Download country, province, and regency boundaries to data/raw/boundaries.

Example: python -m ingestion.download_boundaries
"""

import json
import sys
import zipfile
from pathlib import Path

import requests

from ingestion.download import TIMEOUT_SECONDS, download, is_current, remote_info, write_meta

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "boundaries"
GEOBOUNDARIES_API = "https://www.geoboundaries.org/api/current/gbOpen/IDN"
NATURAL_EARTH_URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip"

# Expected number of areas (provinces from 2017, regencies and cities from 2020)
INDONESIA_LEVELS = {"ADM1": 34, "ADM2": 519}


def ingest_indonesia(level: str, expected: int) -> None:
    response = requests.get(f"{GEOBOUNDARIES_API}/{level}/", timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    source = response.json()
    url = source["simplifiedGeometryGeoJSON"]
    target = RAW_DIR / f"idn_{level.lower()}.geojson"

    info = remote_info(url)
    if is_current(target, info):
        print(f"SKIP   | Indonesia {level} | already downloaded and the source has not changed")
        return

    download(url, target, info)
    features = json.loads(target.read_text(encoding="utf-8"))["features"]
    names = {feature["properties"]["shapeName"] for feature in features}
    if len(features) != expected or len(names) != expected:
        raise ValueError(f"{len(features)} areas, {len(names)} unique names; expected {expected}")
    write_meta(target, url, info, regions=len(features), license=source["boundaryLicense"],
               source=source["boundarySource"], year=source["boundaryYearRepresented"])
    print(f"OK     | Indonesia {level} | {len(features)} areas")


def ingest_countries() -> None:
    target = RAW_DIR / "ne_10m_admin_0_countries.zip"
    info = remote_info(NATURAL_EARTH_URL)
    if is_current(target, info):
        print("SKIP   | Countries | already downloaded and the source has not changed")
        return

    download(NATURAL_EARTH_URL, target, info)
    with zipfile.ZipFile(target) as archive:
        broken = archive.testzip()
        if broken or not any(name.endswith(".shp") for name in archive.namelist()):
            raise ValueError(f"the zip is damaged or has no .shp file ({broken})")
    write_meta(target, NATURAL_EARTH_URL, info, license="Public domain", source="Natural Earth")
    print("OK     | Countries | the shapefile is complete")


def main() -> int:
    jobs = [(f"Indonesia {level}", ingest_indonesia, (level, expected))
            for level, expected in INDONESIA_LEVELS.items()]
    jobs.append(("Countries", ingest_countries, ()))

    failed = False
    for label, job, arguments in jobs:
        try:
            job(*arguments)
        except Exception as error:
            print(f"FAILED | {label} | {type(error).__name__}: {error}")
            failed = True
    print("BOUNDARY INGESTION FAILED" if failed else "BOUNDARY INGESTION SUCCEEDED")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

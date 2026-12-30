"""Connection test: load one small CSV from this computer into the BigQuery sandbox."""

import io
import os
import sys
from pathlib import Path

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

SIXTY_DAYS_MS = 60 * 24 * 60 * 60 * 1000  # the longest table lifetime in the sandbox
CSV_ROWS = "region,avg_mbps\nKota Bogor,50.5\nKota Bandung,60.25\nKota Surabaya,70.0\n"
EXPECTED_ROWS = 3
EXPECTED_SUM = 180.75


def main() -> int:
    key_path = Path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"])
    if not key_path.is_file():
        print(f"FAILED: no key file at {key_path}. Put it in secrets/gcp-key.json")
        return 1

    project = os.environ["GCP_PROJECT_ID"]
    location = os.environ.get("BQ_LOCATION", "US")
    client = bigquery.Client(project=project, location=location)
    print(f"1/4 Login OK, project = {project}")

    dataset = bigquery.Dataset(f"{project}.smoke_test")
    dataset.location = location
    dataset.default_table_expiration_ms = SIXTY_DAYS_MS
    client.create_dataset(dataset, exists_ok=True)
    print(f"2/4 Dataset smoke_test is ready in {location}")

    table_id = f"{project}.smoke_test.hello_bigquery"
    job = client.load_table_from_file(
        io.BytesIO(CSV_ROWS.encode("utf-8")),
        table_id,
        job_config=bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV,
            skip_leading_rows=1,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            schema=[
                bigquery.SchemaField("region", "STRING"),
                bigquery.SchemaField("avg_mbps", "FLOAT64"),
            ],
        ),
    )
    job.result()
    print(f"3/4 Load job finished, {job.output_rows} rows")

    query = f"SELECT COUNT(*) AS n, SUM(avg_mbps) AS total FROM `{table_id}`"
    row = next(iter(client.query(query).result()))
    if row.n != EXPECTED_ROWS or abs(row.total - EXPECTED_SUM) > 1e-9:
        print(f"FAILED: unexpected table contents, n={row.n}, total={row.total}")
        return 1
    print("4/4 Table contents match")
    print("SMOKE TEST SUCCEEDED")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except GoogleAPICallError as error:
        print(f"FAILED in BigQuery: {error}")
        sys.exit(1)

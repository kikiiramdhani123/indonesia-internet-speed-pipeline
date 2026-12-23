# Indonesia Internet Speed Pipeline

Pipeline data kecepatan internet Indonesia per kabupaten/kota, dari 301 juta baris data terbuka Speedtest by Ookla (Q1 2019 – Q3 2026).

Status: **tahap 2 (staging dan intermediate)**. Desain lengkap ada di [docs/design.md](docs/design.md).

## Setup

1. Salin `.env.example` jadi `.env`.
2. Taruh key service account di `secrets/gcp-key.json` (tidak ikut ke Git).
3. Jalankan:

```powershell
docker compose build
docker compose run --rm pipeline python scripts/smoke_test_bigquery.py
```

## Ingestion

```powershell
docker compose run --rm pipeline python -m ingestion.download_ookla --year 2026 --quarter 3
docker compose run --rm pipeline python -m ingestion.download_boundaries
```

File yang sudah lolos verifikasi dan tidak berubah di sumbernya otomatis dilewati.

## Transformasi

```powershell
docker compose run --rm pipeline dbt build --vars '{year: 2026, quarter: 3}'
docker compose run --rm pipeline python scripts/preview_indonesia.py
```

Tanpa `--vars`, dbt memproses semua kuartal yang sudah diunduh.

## Sumber data dan lisensi

- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps, CC BY-NC-SA 4.0.
- Batas kabupaten/kota: geoBoundaries (sumber BPS, WFP, dan OCHA), CC BY 3.0 IGO.
- Batas provinsi: geoBoundaries (sumber OpenStreetMap, Wambacher), ODbL 1.0.
- Batas negara: Made with Natural Earth, public domain.

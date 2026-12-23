# Indonesia Internet Speed Pipeline

Pipeline data kecepatan internet Indonesia per kabupaten/kota, dari 301 juta baris data terbuka Speedtest by Ookla (Q1 2019 – Q3 2026).

Status: **tahap 0 (setup)**. Desain lengkap ada di [docs/design.md](docs/design.md).

## Setup

1. Salin `.env.example` jadi `.env`.
2. Taruh key service account di `secrets/gcp-key.json` (tidak ikut ke Git).
3. Jalankan:

```powershell
docker compose build
docker compose run --rm pipeline python scripts/smoke_test_bigquery.py
```

## Sumber data dan lisensi

- Speedtest® by Ookla® Global Fixed and Mobile Network Performance Maps, CC BY-NC-SA 4.0.
- Batas wilayah: geoBoundaries (sumber BPS dan OCHA), CC BY 3.0 IGO.

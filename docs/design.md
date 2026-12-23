# Desain: Indonesia Internet Speed Pipeline

Disetujui Rizky pada 23 Des 2026. Semua layanan gratis tanpa kartu kredit.

## Tujuan

Mengolah data terbuka Speedtest by Ookla (global) menjadi star schema tentang kecepatan internet Indonesia per kabupaten/kota, dengan pembanding antarnegara.

Pertanyaan yang dijawab:

1. Kabupaten/kota mana yang internetnya paling tertinggal, dan seberapa cepat mengejar sejak 2019?
2. Seberapa jauh selisih jaringan mobile dan fixed di tiap wilayah?
3. Di mana posisi Indonesia dibanding negara lain?

## Sumber data

| Sumber | Isi | Lisensi |
|---|---|---|
| Ookla Open Data (S3 publik, Parquet) | 62 file: 31 kuartal (Q1 2019 – Q3 2026) × mobile dan fixed | CC BY-NC-SA 4.0 |
| geoBoundaries IDN ADM2 | 519 batas kabupaten/kota, versi 2020 | CC BY 3.0 IGO |
| geoBoundaries IDN ADM1 | 34 batas provinsi, versi 2017 | ODbL 1.0 |
| Natural Earth 10m | batas negara | public domain |

Hasil pengukuran 23 Des 2026:

- Total 301.440.856 baris (mobile 117.445.731, fixed 183.995.125), 15,7 GB Parquet.
- Q3 2026: 10.118.288 baris global. Yang titiknya jatuh di Indonesia 437.283 baris (mobile 181.801, fixed 255.482), berisi 8,9 juta tes, mengisi 518 dari 519 kabupaten/kota.
- `quadkey` unik per file pada Q3 2026.
- Schema drift: file 2019 (4 kuartal) dan Q3 2021 tidak punya `tile_x`, `tile_y`, `avg_lat_down_ms`, `avg_lat_up_ms`. Koordinat dihitung dari kolom `tile` atau `quadkey`.

## Arsitektur

```
Ookla S3 + geoBoundaries
   │  Airflow (Docker): jadwal per kuartal + backfill
   ▼
data/raw (Parquet mentah di laptop)
   ▼
dbt + DuckDB: seragamkan skema, cleaning, spatial join (301 juta baris)
   ▼
Parquet hasil per kuartal × jenis jaringan
   │  load job WRITE_TRUNCATE, satu tabel per kuartal × jenis jaringan
   ▼
BigQuery sandbox: dbt membentuk star schema
   ▼
Data Studio
```

## Model data

| Tabel | Grain (satu baris =) | Isi utama |
|---|---|---|
| `fct_network_performance` | satu petak di Indonesia × kuartal × jenis jaringan | download, upload, latency, jumlah tes, jumlah device |
| `fct_country_quarter` | satu negara × kuartal × jenis jaringan | total tes dan pembilang rata-rata tertimbang |
| `dim_region` | satu kabupaten/kota | nama, provinsi |
| `dim_country` | satu negara | nama, kode ISO |
| `dim_quarter` | satu kuartal | tahun, kuartal, tanggal mulai |
| `dim_network_type` | mobile atau fixed | nama |

Aturan metrik: rata-rata kecepatan selalu ditimbang dengan `tests`. Hasilnya bukan median resmi Ookla, dan jumlah `devices` tidak boleh dijumlah lintas petak atau kuartal sebagai jumlah orang unik.

## Keputusan desain

| Keputusan | Alasan |
|---|---|
| DuckDB untuk olahan berat | Kolumnar seperti BigQuery dan bisa membaca Parquet langsung. Pada tes 20,4 juta baris (2 core), 5–31 kali lebih cepat dari PostgreSQL 16. |
| Hanya data Indonesia dan agregat negara yang masuk BigQuery | Kuota sandbox 10 GiB berlaku seumur hidup project; menghapus data tidak mengembalikannya. |
| Satu tabel per kuartal × jenis jaringan | Load ulang cukup menimpa satu tabel, tanpa DML. |
| Clustering, bukan partition per tanggal | Partition kuartal lama langsung melewati batas umur 60 hari di sandbox. |
| Lokasi BigQuery `US` | Lokasi dataset tidak bisa diubah setelah dibuat; dipilih satu untuk semuanya. |
| dbt Core 1.11.17, bukan 1.12 atau 2.0 | Versi 1.12 mengunduh file dari GitHub Releases waktu di-install, dan koneksi itu diputus di laptop pengembangan. Critical support 1.11 berakhir 18 Des 2026, jadi naik versi kalau akses GitHub Releases sudah tersedia. |

## Batasan yang ditulis di README

- Batas wilayah versi 2020, jadi provinsi hasil pemekaran Papua 2022 belum ada.
- Satu baris adalah rata-rata tes di satu petak sekitar 600 × 600 meter; data operator tidak tersedia.
- Tabel BigQuery kedaluwarsa setelah 60 hari dan dibangun ulang dengan menjalankan DAG.

## Tahapan

| Tahap | Yang dikerjakan | Selesai kalau |
|---|---|---|
| 0. Setup | Docker, sandbox, uji koneksi, repo | smoke test BigQuery sukses |
| 1. Ingestion | unduh Ookla dan batas wilayah, mulai dari 1 kuartal | jumlah baris sama dengan metadata Parquet |
| 2. Staging + intermediate | seragamkan skema, cleaning, spatial join | semua dbt test lolos |
| 3. Marts | star schema | total tes sama dengan data hulu |
| 4. Airflow | satu DAG, backfill 31 kuartal | sukses dari nol |
| 5. Rilis BigQuery | load dan dbt target `bigquery` | angka sama dengan DuckDB |
| 6. Dashboard | Data Studio 1–2 halaman | link publik dan screenshot tersimpan |
| 7. CI + README | GitHub Actions, dbt docs, README | orang lain bisa menjalankannya dari README |

Repo: `indonesia-internet-speed-pipeline` (terpisah). Setelah selesai, `my_portfolio` diisi ringkasan dan link.

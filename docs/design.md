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
| geoBoundaries IDN ADM2 | 519 poligon versi 2020: 514 kabupaten/kota + 5 area lain (danau, waduk, hutan) | CC BY 3.0 IGO |
| geoBoundaries IDN ADM1 | 34 batas provinsi, versi 2017 | ODbL 1.0 |
| Natural Earth 10m | batas negara | public domain |

Hasil pengukuran 23 Des 2026:

- Total 301.440.856 baris (mobile 117.445.731, fixed 183.995.125), 15,7 GB Parquet.
- Q3 2026: 10.118.288 baris global. Yang titiknya jatuh di kabupaten/kota 437.126 baris (mobile 181.714, fixed 255.412), berisi 8,9 juta tes, mengisi seluruh 514 kabupaten/kota.
- `quadkey` unik per file pada Q3 2026.
- Schema drift: file 2019 (4 kuartal) dan Q3 2021 tidak punya `tile_x`, `tile_y`, `avg_lat_down_ms`, `avg_lat_up_ms`. Koordinat dihitung dari `quadkey` untuk semua kuartal; selisihnya dengan kolom resmi hanya pembulatan (maksimal 0,00005 derajat).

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
| `fct_country_quarter` | satu negara × kuartal × jenis jaringan | rata-rata tertimbang, jumlah tes, jumlah petak |
| `dim_region` | satu kabupaten/kota | nama, provinsi |
| `dim_country` | satu negara, plus baris `UNK` | nama, benua, penanda ASEAN |
| `dim_quarter` | satu kuartal | tahun, kuartal, tanggal mulai |
| `dim_network_type` | mobile atau fixed | nama |
| `rpt_region_quarter` | satu kabupaten/kota × kuartal × jenis jaringan | tabel siap pakai untuk dashboard, termasuk pertumbuhan tahunan |
| `rpt_country_quarter` | satu negara × kuartal × jenis jaringan | tabel siap pakai untuk dashboard, tanpa baris `UNK` |

Aturan metrik: rata-rata kecepatan selalu ditimbang dengan `tests`. Hasilnya bukan median resmi Ookla, dan jumlah `devices` tidak boleh dijumlah lintas petak atau kuartal sebagai jumlah orang unik.

## Keputusan desain

| Keputusan | Alasan |
|---|---|
| DuckDB untuk olahan berat | Kolumnar seperti BigQuery dan bisa membaca Parquet langsung. Pada tes 20,4 juta baris (2 core), 5–31 kali lebih cepat dari PostgreSQL 16. |
| Hanya data Indonesia dan agregat negara yang masuk BigQuery | Kuota sandbox 10 GiB berlaku seumur hidup project; menghapus data tidak mengembalikannya. |
| Satu tabel per kuartal × jenis jaringan | Load ulang cukup menimpa satu tabel, tanpa DML. |
| Clustering, bukan partition per tanggal | Partition kuartal lama langsung melewati batas umur 60 hari di sandbox. |
| Lokasi petak disimpan di `int_tile_locations` (incremental) | Lokasi petak tidak berubah, jadi kuartal berikutnya cukup memproses petak baru. |
| Batas negara dipotong per 1 × 1 derajat | Join 7,9 juta petak ke negara turun dari lebih dari 9 menit (dihentikan) menjadi 14 detik (2 core). |
| Generic test dibuat sendiri, tanpa dbt_utils | `dbt deps` mengunduh paket dari GitHub. |
| Strategi incremental `replace_slice` buatan sendiri | `delete+insert` bawaan mencocokkan setiap baris lama dengan setiap baris baru. Run ulang satu kuartal macet lebih dari 8 menit (dihentikan); sekarang satu `dbt build` 28 detik. |
| Petak tanpa negara masuk ke baris `UNK` | Total tes di fact table tetap sama persis dengan sumbernya. |
| Wilayah dengan kurang dari 100 tes ditandai `is_low_sample` | Rata-ratanya kurang bisa diandalkan, dan tidak dipakai sebagai pembanding tahunan. Angka 100 adalah asumsi. |
| Satu task `dbt_build` per run, bukan satu task per layer | View staging menunjuk ke satu kuartal. Kalau layer dipisah, dua run bisa saling menimpa view di tengah jalan. |
| Pool Airflow `duckdb` berisi 1 slot | DuckDB hanya mengizinkan satu proses menulis. Download tetap boleh paralel. |
| dbt di virtual environment sendiri di image Airflow | Airflow dan dbt butuh versi paket yang berbeda. |
| `catchup=False`, histori lewat Backfill | Mengaktifkan DAG tidak langsung mengunduh 15 GB. |
| Model marts yang sama dipakai di DuckDB dan BigQuery | Target BigQuery hanya mengganti layer `int_*` dengan view ke tabel hasil load. |
| `fct_network_performance` berupa view di BigQuery | 9 juta baris cukup disimpan sekali, supaya hemat kuota 10 GiB. |
| Load dilewati kalau isi tabel tidak berubah | Sidik jari isi tabel disimpan sebagai label BigQuery. |
| DAG `publish_to_bigquery` dijalankan manual | Setiap load penuh memakan sekitar 0,65 GiB dari kuota seumur hidup. |
| Penanda `is_latest_quarter` dan `is_trend_comparable` dihitung di dbt | Filter dashboard ikut kuartal terbaru tanpa diubah manual, dan tren fixed otomatis mulai dari Q1 2022. |
| Lokasi BigQuery `US` | Lokasi dataset tidak bisa diubah setelah dibuat; dipilih satu untuk semuanya. |
| dbt Core 1.11.17, bukan 1.12 atau 2.0 | Versi 1.12 mengunduh file dari GitHub Releases waktu di-install, dan koneksi itu diputus di laptop pengembangan. Critical support 1.11 berakhir 18 Des 2026, jadi naik versi kalau akses GitHub Releases sudah tersedia. |

## Batasan yang ditulis di README

- Batas wilayah versi 2020, jadi provinsi hasil pemekaran Papua 2022 belum ada.
- Sekitar 1,9% tes dunia tidak punya negara karena titik tengah petaknya jatuh di laut.
- Tren fixed Indonesia sebelum Q1 2022 tidak bisa dibandingkan langsung dengan sesudahnya: cakupan petak di data Ookla melonjak sekitar 4 kali lipat (sudah dicek di file mentah). Tren mobile tidak terkena.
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

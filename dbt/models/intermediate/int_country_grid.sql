-- Satu baris = potongan satu negara di satu kotak 1 x 1 derajat.
-- Dipotong dua tahap (10 derajat, lalu 1 derajat) supaya cepat.

with coarse as (
    {{ clip_to_grid(ref('stg_natural_earth__countries'), 10) }}
)

{{ clip_to_grid('coarse', 1) }}

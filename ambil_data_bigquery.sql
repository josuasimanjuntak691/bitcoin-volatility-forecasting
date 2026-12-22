-- Data blok Bitcoin sejak 1 Januari 2024 (UTC).
-- Jalankan di BigQuery, lalu simpan hasilnya sebagai bitcoin_blocks_2024_terbaru.csv
SELECT DATE(`timestamp`) AS tanggal, *
FROM `bigquery-public-data.crypto_bitcoin.blocks`
WHERE `timestamp` >= TIMESTAMP('2024-01-01 00:00:00')
ORDER BY number

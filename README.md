# Meramal Gejolak Harian Bitcoin

Aplikasi web yang meramal **seberapa besar** harga Bitcoin akan bergerak hari ini, dibuat dengan Streamlit dan model SARIMAX.

**[Buka aplikasinya](https://bitcoin-volatility-forecasting-w4lkfnztjyu3kmundwvyoi.streamlit.app/)**

[![Tampilan aplikasi, ramalan untuk 19 Desember 2026](images/aplikasi.png)](https://bitcoin-volatility-forecasting-w4lkfnztjyu3kmundwvyoi.streamlit.app/)

Di 351 hari pengujian pada 2026, ramalannya meleset rata-rata 0,46 poin persen, 18% lebih baik dari patokan rata-rata 7 hari. Aplikasi ini **tidak** meramal arah naik atau turun, karena dalam pengujian tidak ada model yang mampu melakukannya.

## Yang ada di aplikasi

- **Ramalan gejolak hari ini**, lengkap dengan rentang 80%
- **Gerakan harga yang wajar** untuk hari ini
- **Grafik ramalan dan kenyataan** sejak dua bulan sebelumnya
- **Tabel tujuh hari terakhir**, supaya ramalan yang meleset juga terlihat

Ramalannya berganti sekali sehari, mulai pukul 07.00 WIB (00.00 UTC), dari data Binance. Modelnya dilatih ulang tiap awal bulan. Kalau Binance tidak bisa diakses, aplikasi menampilkan peringatan dan memakai data yang tersimpan di repo.

Menjalankannya di komputer sendiri (Python 3.12):

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```

## Hasil pengujian model

Diuji di 351 hari pada 2026. Model dilatih ulang tiap bulan dan meramal satu hari ke depan.

![Ramalan SARIMAX dan kenyataan di 2026](images/ramalan_sarimax_2026.png)

| Model | MAE gejolak | Dibanding patokan | MAE return |
|---|---|---|---|
| **SARIMAX** | **0,460** | **18,1% lebih baik** | 1,745 |
| VAR | 0,491 | 12,6% lebih baik | 1,832 |
| HAR | 0,499 | 11,2% lebih baik | 1,736 |
| ARIMA | 0,504 | 10,3% lebih baik | 1,734 |
| Patokan | 0,562 | - | **1,723** |

Patokan gejolak adalah rata-rata 7 hari terakhir. Patokan return adalah 0%.

- **Gejolak bisa diramal.** MAPE SARIMAX 23,9%, dan 80,9% kenyataan masuk ke rentang ramalan 80%.
- **Arah harga tidak bisa diramal.** Tidak ada model yang mengalahkan tebakan 0%.
- **Akhir pekan lebih tenang.** Gejolaknya sekitar 42% lebih rendah, dengan faktor lain dianggap sama.
- **Tekanan beli menjelaskan harga, tapi tidak meramalnya.** Korelasinya dengan return 0,53 di hari yang sama, dan hanya 0,02 dengan return hari berikutnya.

## Data

| Sumber | Isi |
|---|---|
| BigQuery `crypto_bitcoin.blocks` | Blok dan jumlah transaksi |
| Yahoo Finance (BTC-USD) | Harga penutupan dan volume harian |
| Binance (BTC/USDT) | Pembelian dan penjualan per 10 menit |

Periodenya 1 Januari 2024 sampai 18 Desember 2026. Gejolak dihitung dari perubahan harga setiap 10 menit dalam satu hari.

Aplikasi hanya memakai data Binance, sedangkan notebook memakai volume dari Yahoo Finance. Hasil ujinya setara: MAE keduanya 0,460.

## Isi repo

| File | Isi |
|---|---|
| `app/` | Aplikasi web Streamlit |
| `bitcoin_volatility_forecasting.ipynb` | Seluruh proses: data, EDA, fitur, model, ramalan |
| `fitur.csv` | Tabel fitur harian yang dipakai semua model |
| `sarimax_gejolak_btc.pkl` | Model akhir |
| `ambil_data_bigquery.sql` | Query untuk mengambil data blok |

## Cara menjalankan notebook

1. Pasang paketnya dengan `pip install -r requirements.txt`. Proyek ini dibuat dengan Python 3.9.
2. Jalankan `ambil_data_bigquery.sql` di BigQuery, lalu simpan hasilnya di folder ini sebagai `bitcoin_blocks_2024_terbaru.csv`.
3. Jalankan `bitcoin_volatility_forecasting.ipynb`. Data Yahoo dan Binance diambil otomatis.

Memakai model yang sudah tersimpan:

```python
import pickle
import numpy as np
import pandas as pd

with open("sarimax_gejolak_btc.pkl", "rb") as f:
    paket = pickle.load(f)

# persen beli - 50, volume relatif, dan 1 kalau hari yang diramal akhir pekan
masukan = pd.DataFrame([[0.39, -0.42, 1]], columns=paket["fitur"])
hasil = paket["model"].get_forecast(1, exog=masukan)
print(f"Ramalan gejolak: {np.exp(np.asarray(hasil.predicted_mean)[0]):.2f}%")
```

## Keterbatasan

- Lonjakan mendadak sering terlewat. Pada 3-5 Desember 2026 model menebak 2,1-3,6%, kenyataannya 7,2-8,1%.
- Yang diuji hanya ramalan satu hari ke depan. Ramalan 2-4 hari belum diuji.
- Keunggulan SARIMAX atas HAR yang diberi informasi akhir pekan (MAE 0,479) belum meyakinkan secara statistik (p = 0,16).
- Data jual beli hanya dari Binance, bukan seluruh pasar.

Proyek ini untuk belajar, bukan saran investasi.

## Pembuat

**Josua Simanjuntak**: [LinkedIn](https://linkedin.com/in/josua-simanjuntak1) | [GitHub](https://github.com/josuasimanjuntak691)

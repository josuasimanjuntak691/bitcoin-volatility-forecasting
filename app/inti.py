"""Pengambilan data dan peramalan gejolak harian Bitcoin (dipakai oleh app.py)."""
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from statsmodels.tsa.statespace.sarimax import SARIMAX

URL = "https://data-api.binance.vision/api/v3/klines"  # alamat Binance untuk data pasar publik
FILE_DASAR = Path(__file__).parent / "data_harian.csv"
FITUR = ["tekanan_beli", "volume_relatif", "besok_akhir_pekan"]
SETELAN = dict(order=(1, 0, 1), seasonal_order=(1, 0, 0, 7), trend="c")
SEHARI = pd.Timedelta(days=1)


def muat_dasar():
    """Data harian yang disertakan di repo."""
    return pd.read_csv(FILE_DASAR, index_col="tanggal", parse_dates=True)


def ringkas_harian(lilin, harga_sebelumnya):
    """Ubah data 5 menit menjadi satu baris per hari, dengan cara yang sama seperti di notebook."""
    t = lilin.set_index("waktu")[["btc", "total", "beli"]].resample("10min").sum()
    t = t[t["btc"] > 0]
    harga = (t["total"] / t["btc"]).round()
    perubahan = np.log(harga / harga.shift(1).fillna(harga_sebelumnya)) * 100
    hari = t.index.normalize()
    return pd.DataFrame({
        "harga_tutup": harga.groupby(hari).last(),
        "gejolak": np.sqrt((perubahan ** 2).groupby(hari).sum()),
        "beli_juta": t["beli"].groupby(hari).sum() / 1e6,
        "jual_juta": (t["total"] - t["beli"]).groupby(hari).sum() / 1e6,
    }).rename_axis("tanggal")


def ambil_baru(dasar, hari_ini):
    """Ambil hari-hari lengkap setelah data dasar, sampai kemarin (UTC)."""
    awal = int((dasar.index[-1] + SEHARI).timestamp() * 1000)
    akhir = int(hari_ini.timestamp() * 1000) - 1
    baris = []
    with requests.Session() as sesi:
        while awal <= akhir:
            r = sesi.get(URL, timeout=20, params={
                "symbol": "BTCUSDT", "interval": "5m", "limit": 1000,
                "startTime": awal, "endTime": akhir})
            r.raise_for_status()
            hasil = r.json()
            if not hasil:
                break
            baris += [(h[0], float(h[5]), float(h[7]), float(h[10])) for h in hasil]
            awal = hasil[-1][0] + 300_000
    if not baris:
        return dasar
    lilin = pd.DataFrame(baris, columns=["waktu", "btc", "total", "beli"])
    lilin["waktu"] = pd.to_datetime(lilin["waktu"], unit="ms")
    gabung = pd.concat([dasar, ringkas_harian(lilin, dasar["harga_tutup"].iloc[-1])])
    if len(gabung) != (gabung.index[-1] - gabung.index[0]).days + 1:
        raise ValueError("Ada hari yang hilang di data Binance")
    return gabung


def buat_fitur(harian):
    """Baris hari t berisi fitur hari t dan target gejolak hari t+1."""
    total = harian["beli_juta"] + harian["jual_juta"]
    f = pd.DataFrame({
        "tekanan_beli": harian["beli_juta"] / total * 100 - 50,
        "volume_relatif": np.log(total / total.rolling(30).mean()),
        "besok_akhir_pekan": ((harian.index + SEHARI).dayofweek >= 5).astype(int),
        "target": np.log(harian["gejolak"]).shift(-1),
    }, index=harian.index)
    return f.iloc[29:]


def ramal(harian, jumlah_bulan=3):
    """Ramalan 1 hari ke depan. Model dilatih ulang tiap bulan, hanya dari data sebelum bulan itu."""
    f = buat_fitur(harian)
    X = f[FITUR].reset_index(drop=True)
    z = f["target"].reset_index(drop=True)
    hari_target = f.index + SEHARI
    bulan = hari_target.to_period("M")
    n = len(f)  # baris terakhir belum punya target: itulah yang diramal
    bagian = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for b in sorted(bulan.unique())[-jumlah_bulan:]:
            latih = int((bulan < b).sum())
            baris = np.where(bulan == b)[0]
            tahu = min(baris[-1] + 1, n - 1)
            m = SARIMAX(z[:latih], exog=X[:latih], **SETELAN).fit(disp=False, maxiter=200)
            if tahu > latih:
                m = m.append(z[latih:tahu], exog=X[latih:tahu])
            luar = X[tahu:baris[-1] + 1]
            p = m.get_prediction(baris[0], baris[-1], exog=luar if len(luar) else None)
            batas = np.exp(np.asarray(p.conf_int(alpha=0.2)))
            bagian.append(pd.DataFrame({
                "ramalan": np.exp(np.asarray(p.predicted_mean)),
                "bawah": batas[:, 0], "atas": batas[:, 1]}, index=hari_target[baris]))
    hasil = pd.concat(bagian)
    hasil["aktual"] = harian["gejolak"].reindex(hasil.index)
    hasil["harga_awal"] = harian["harga_tutup"].shift(1, freq="D").reindex(hasil.index)
    hasil["harga_bawah"] = hasil["harga_awal"] * np.exp(-hasil["ramalan"] / 100)
    hasil["harga_atas"] = hasil["harga_awal"] * np.exp(hasil["ramalan"] / 100)
    hasil["harga_tutup"] = harian["harga_tutup"].reindex(hasil.index)
    return hasil.rename_axis("tanggal")

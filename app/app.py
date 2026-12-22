import altair as alt
import pandas as pd
import streamlit as st

from inti import ambil_baru, muat_dasar, ramal

st.set_page_config(page_title="Gejolak Harian Bitcoin", layout="wide")

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def tanggal_id(t):
    return f"{HARI[t.dayofweek]}, {t.day} {BULAN[t.month - 1]} {t.year}"


def angka(x, desimal=0):
    return f"{x:,.{desimal}f}".replace(",", "#").replace(".", ",").replace("#", ".")


@st.cache_data(ttl=6 * 3600, max_entries=2, show_spinner="Mengambil data dan menghitung ramalan...")
def hitung(hari_ini):
    harian = ambil_baru(muat_dasar(), hari_ini)
    return harian, ramal(harian)


@st.cache_data(show_spinner="Menghitung ramalan dari data tersimpan...")
def hitung_dasar():
    harian = muat_dasar()
    return harian, ramal(harian)


hari_ini = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
try:
    harian, hasil = hitung(hari_ini)
except Exception as e:  # Binance tidak terjangkau: tetap tampilkan data tersimpan
    print("Gagal mengambil data terbaru:", repr(e))
    harian, hasil = hitung_dasar()

besok = hasil.iloc[-1]
tgl = hasil.index[-1]
lampau = hasil.dropna(subset=["aktual"])

st.title("Seberapa besar Bitcoin akan bergerak?")
st.write("Ramalan gejolak harian dengan model SARIMAX. Yang diramal adalah **besar** gerakan harga, "
         "bukan arah naik atau turunnya.")

if tgl < hari_ini:
    st.warning(f"Data terbaru tidak bisa diambil. Ramalan ini dibuat dari data sampai "
               f"{tanggal_id(harian.index[-1])}, jadi bukan untuk hari ini.")

st.subheader(f"Ramalan untuk {tanggal_id(tgl)}")
setahun = harian["gejolak"].iloc[-365:]
tenang, liar = setahun.quantile([1 / 3, 2 / 3])
kondisi = "Tenang" if besok["ramalan"] < tenang else "Liar" if besok["ramalan"] > liar else "Biasa"

k1, k2, k3 = st.columns(3)
k1.metric("Gejolak", f"{angka(besok['ramalan'], 2)}%")
k1.caption(f"Rentang 80%: {angka(besok['bawah'], 2)}% sampai {angka(besok['atas'], 2)}%")
k2.metric("Kondisi", kondisi)
k2.caption("Dibanding gejolak 365 hari terakhir")
k3.metric("Harga penutupan sebelumnya", f"{angka(besok['harga_awal'])} USDT")
k3.caption(f"Gerakan yang wajar: {angka(besok['harga_bawah'])} sampai {angka(besok['harga_atas'])}. "
           "Sekitar 1 dari 3 hari akan keluar dari rentang ini.")

st.subheader("Ramalan dan kenyataan")
g = hasil.reset_index()
x = alt.X("tanggal:T", title=None, axis=alt.Axis(format="%d/%m", labelOverlap=True))
warna = alt.Scale(domain=["Kenyataan", "Ramalan"], range=["#8a8f98", "#257de0"])
panjang = g.melt("tanggal", ["aktual", "ramalan"], "jenis", "gejolak").dropna()
panjang["jenis"] = panjang["jenis"].map({"aktual": "Kenyataan", "ramalan": "Ramalan"})
pita = alt.Chart(g).mark_area(opacity=0.18, color="#257de0").encode(
    x=x, y=alt.Y("bawah:Q", title="Gejolak (%)"), y2="atas:Q")
garis = alt.Chart(panjang).mark_line(strokeWidth=2).encode(
    x=x, y="gejolak:Q", color=alt.Color("jenis:N", scale=warna, title=None, legend=alt.Legend(orient="top")),
    tooltip=[alt.Tooltip("tanggal:T", title="Tanggal", format="%d/%m/%Y"),
             alt.Tooltip("jenis:N", title="Jenis"),
             alt.Tooltip("gejolak:Q", title="Gejolak (%)", format=".2f")])
titik = alt.Chart(g.tail(1)).mark_point(size=90, filled=True, color="#257de0").encode(x=x, y="ramalan:Q")
st.altair_chart((pita + garis + titik).properties(height=360), width="stretch")
st.caption("Area biru adalah rentang 80%. Setiap ramalan dibuat hanya dari data sebelum hari itu.")

masuk = lampau["aktual"].between(lampau["bawah"], lampau["atas"]).mean() * 100
galat = (lampau["ramalan"] - lampau["aktual"]).abs().mean()
c1, c2 = st.columns(2)
c1.metric(f"Rata-rata meleset, {len(lampau)} hari terakhir", f"{angka(galat, 2)} poin persen")
c2.metric("Kenyataan masuk rentang 80%", f"{angka(masuk)}% hari")

st.subheader("Tujuh hari terakhir")
tabel = lampau.tail(7).iloc[::-1]
st.dataframe(pd.DataFrame({
    "Tanggal": [tanggal_id(t) for t in tabel.index],
    "Ramalan": [f"{angka(v, 2)}%" for v in tabel["ramalan"]],
    "Kenyataan": [f"{angka(v, 2)}%" for v in tabel["aktual"]],
    "Gerakan harga wajar": [f"{angka(a)} - {angka(b)}" for a, b in zip(tabel["harga_bawah"], tabel["harga_atas"])],
    "Harga penutupan": [angka(v) for v in tabel["harga_tutup"]],
    "Harga di dalam rentang": ["Ya" if a <= v <= b else "Tidak" for a, v, b in
                               zip(tabel["harga_bawah"], tabel["harga_tutup"], tabel["harga_atas"])],
}), hide_index=True, width="stretch")

with st.expander("Cara membaca dan keterbatasannya"):
    st.markdown("""
- **Gejolak** dihitung dari perubahan harga setiap 10 menit dalam satu hari. Makin tinggi, makin liar.
- **Satu hari** mengikuti waktu UTC, yaitu pukul 07.00 sampai 07.00 WIB berikutnya.
- **Lonjakan mendadak**, misalnya karena berita, sering terlewat oleh model.
- **Arah harga tidak diramal.** Dalam pengujian, tidak ada model yang mengalahkan tebakan bahwa harga tidak berubah.
- Model dilatih ulang otomatis setiap awal bulan. Pada 351 hari pengujian di 2026, rata-rata melesetnya 0,46 poin persen.
- Data hanya dari pasangan BTC/USDT di Binance, bukan seluruh pasar.
""")

st.caption("Untuk belajar, bukan saran investasi. "
           "[Kode dan penjelasan di GitHub](https://github.com/josuasimanjuntak691/bitcoin-volatility-forecasting)")

# pages/2_Dashboard_Analisis.py

import streamlit as st

st.set_page_config(layout="wide", page_title="Dashboard Analisis")

st.title("📊 Dashboard Analisis")
st.write("Halaman ini akan menampilkan statistik dan visualisasi dari semua dokumen yang telah diverifikasi.")
st.warning("⚠️ Fitur ini masih dalam tahap pengembangan.")
st.info("Di masa depan, halaman ini akan terhubung ke database untuk menampilkan:"
        "\n- Grafik tren skor kepatuhan dari waktu ke waktu."
        "\n- Item checklist yang paling sering gagal."
        "\n- Performa verifikasi berdasarkan jenis proyek atau Witel.")
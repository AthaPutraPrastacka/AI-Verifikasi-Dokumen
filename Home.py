# Home.py
import streamlit as st
from modules.authenticator import authenticated_prosedur

# Panggil prosedur otentikasi di paling atas
# Fungsi ini akan menampilkan form login jika diperlukan
if authenticated_prosedur():
    # --- Tampilan Halaman Utama Setelah Login Berhasil ---
    st.set_page_config(layout="wide", page_title="Beranda")
    
    st.title("Selamat Datang di Aplikasi AI Verifikasi Dokumen")
    st.write(
        "Ini adalah pusat kendali untuk sistem verifikasi dokumen otomatis Anda. "
        "Gunakan menu navigasi di sidebar untuk mengakses fitur-fitur aplikasi."
    )
    st.divider()

    st.header("Fitur Utama Aplikasi")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🤖 Verifikasi Otomatis")
        st.write(
            "Unggah paket dokumen Anda dalam satu file PDF, dan biarkan AI melakukan analisis mendalam."
        )
        st.info("Pilih halaman **Verifikasi Dokumen** di sidebar untuk memulai.")

    with col2:
        st.subheader("📊 Dashboard & Analisis")
        st.write(
            "Lihat ringkasan statistik dari semua dokumen yang pernah diverifikasi."
        )
        st.warning("Fitur ini masih dalam tahap pengembangan.")
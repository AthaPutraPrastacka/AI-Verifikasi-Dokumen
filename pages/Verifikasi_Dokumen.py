# pages/1_Verifikasi_Dokumen.py
import streamlit as st
import pandas as pd
import os
import io
import sys

# Tambahkan path ke folder utama agar bisa impor modul
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from main import process_verification
from modules.authenticator import authenticated_prosedur

# Panggil prosedur otentikasi di paling atas
if authenticated_prosedur():
    st.set_page_config(layout="wide", page_title="Verifikasi Dokumen")

    st.title("📄 Verifikasi Dokumen Proyek")
    st.write("Silakan pilih jenis dokumen, unggah dokumen PDF Anda, lalu mulai prosesnya.")

    st.subheader("1. Pilih Jenis Dokumen")
    doc_type = st.selectbox(
        "Pilih jenis checklist yang akan digunakan:",
        options=["BAUT", "BAUT-I"]
    )

    st.subheader("2. Unggah Dokumen PDF")
    uploaded_file = st.file_uploader(
        "Pilih file PDF proyek Anda di sini:",
        type="pdf",
        label_visibility="collapsed",
    )

    if uploaded_file is not None:
        if st.button("🚀 Mulai Verifikasi Sekarang!", type="primary", use_container_width=True):
            temp_pdf_path = os.path.join("temp_uploads", uploaded_file.name)
            with open(temp_pdf_path, "wb") as f:
                f.write(uploaded_file.getbuffer())

            with st.spinner('⏳ AI sedang bekerja... Harap tunggu...'):
                current_user = st.session_state.get("username", "unknown_user")
                try:
                    results, score, level = process_verification(temp_pdf_path, doc_type, current_user)
                    from Verifikasi_Fuzzy_Fix import render_summary
                finally:
                    if os.path.exists(temp_pdf_path):
                        os.remove(temp_pdf_path)

            st.success("✅ Verifikasi Selesai!")
            st.divider()

            st.subheader("Ringkasan Hasil Analisis")
            col1, col2 = st.columns(2)
            with col1:
                st.metric(label="Skor Kepatuhan Dokumen", value=f"{score:.2f}%", delta=level)
            with col2:
                st.progress(int(score))
                if level == "SANGAT BAIK":
                    st.success("Dokumen sangat lengkap dan sesuai standar.")
                elif level == "BAIK":
                    st.info("Dokumen sudah baik, ada beberapa item minor yang bisa diperiksa.")
                else:
                    st.warning("Dokumen kurang lengkap atau ditemukan masalah. Perlu review manual.")

            st.subheader("Laporan Detail Kelengkapan")
            render_summary(score, level, results)
            
            # BAGIAN INI DIHILANGKAN - TABEL STREAMLIT DATAFRAME
            # Langsung ke download button saja
            
            if results:
                df_results = pd.DataFrame(results)
                df_display = df_results.rename(columns={
                    'kategori': 'Kategori',
                    'name': 'Item',
                    'status': 'Status',
                    'keterangan': 'Keterangan',
                    'halaman': 'Halaman'
                })

                # Prepare Excel download
                output = io.BytesIO()
                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    df_display.to_excel(writer, index=False, sheet_name='LaporanVerifikasi')

                st.download_button(
                    label="📥 Download Laporan Lengkap sebagai Excel",
                    data=output.getvalue(),
                    file_name=f"Laporan_{os.path.splitext(uploaded_file.name)[0]}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
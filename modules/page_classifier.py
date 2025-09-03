def classify_page_by_keywords(page_text: str) -> str:
    """
    Mengklasifikasikan halaman berdasarkan kata kunci dengan urutan prioritas
    untuk menghindari kesalahan klasifikasi.
    """
    text_upper = page_text.upper()

    # --- PRIORITAS 1: Judul Dokumen yang Sangat Spesifik & Unik ---
    if "BERITA ACARA" in text_upper and "TEST COMMISSIONING" in text_upper:
        return "BA_TESTCOMM"
    if "BILL OF QUANTITY" in text_upper or "BOQ UJI TERIMA" in text_upper:
        return "BOQ_AKHIR"
    if "DAFTAR HADIR UJI TERIMA" in text_upper:
        return "DAFTAR_HADIR"
    if "SK/PENUNJUKAN" in text_upper and ("TEAM UJI TERIMA" in text_upper or "PELAKSANAAN UJI TERIMA" in text_upper):
        return "SK_TEAM"
    if "NOTA DINAS" in text_upper and "PELAKSANAAN UJI TERIMA" in text_upper:
        return "NOTA_DINAS"
    
    # --- PRIORITAS 2: Judul Dokumen yang Sedikit Lebih Umum ---
    if "BERITA ACARA UJI TERIMA" in text_upper and "BAUT" in text_upper:
        return "BAUT"
    if "CHECKLIST VERIFIKASI BA UJI TERIMA" in text_upper:
        return "BAUT"
    if "SURAT PERMINTAAN UJI TERIMA" in text_upper or "PERMOHONAN UJI TERIMA" in text_upper:
        return "SURAT_PERMINTAAN"
    if "LAPORAN UJI TERIMA" in text_upper:
        return "LAPORAN_UT"
        
    # --- PRIORITAS 3: Dokumen Lampiran Visual yang Mungkin Punya Judul ---
    if "AS BUILD DRAWING" in text_upper or "SKEMA KABEL" in text_upper or "PETA LOKASI" in text_upper:
        return "REDLINE_DRAWING"
    if "OTDR REPORT" in text_upper or "DATA PENGUKURAN OPM" in text_upper or "FOTO PENGUKURAN OPM" in text_upper:
        return "HASIL_CAPTURE"
    
    evidence_keywords = [
        "EVIDENCE PHOTO", "DOKUMENTASI UJI TERIMA", "EVIDENCE UJI TERIMA", 
        "DOKUMENTASI INSTALASI", "EVIDENCE MATERIAL TERPASANG"
    ]
    if any(keyword in text_upper for keyword in evidence_keywords):
        return "EVIDENCE_PHOTO"
        
    # Jika tidak ada keyword yang cocok, serahkan ke Deep Learning
    return "UNKNOWN"

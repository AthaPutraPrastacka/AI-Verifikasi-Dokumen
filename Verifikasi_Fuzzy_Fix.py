import streamlit as st
import streamlit.components.v1 as components

# Template untuk masing-masing jenis dokumen
VERIFICATION_TEMPLATES = {
    "BAUT": [
        {"kategori": "BA Uji Terima dan Laporan Uji Terima", "name": "BAUT"},
        {"kategori": "BA Uji Terima dan Laporan Uji Terima", "name": "Laporan UT"},
        {"kategori": "Permintaan Uji Terima Mitra", "name": "Surat Permintaan Uji Terima dari Mitra"},
        {"kategori": "Permintaan Uji Terima Mitra", "name": "BA Test Commissioning dan Lampirannya"},
        {"kategori": "Pelaksanaan Uji Terima", "name": "SK/Penunjukan Team Uji Terima"},
        {"kategori": "Pelaksanaan Uji Terima", "name": "Nota Dinas Pelaksanaan Uji Terima"},
        {"kategori": "Lampiran Uji Terima", "name": "Red line drawing"},
        {"kategori": "Lampiran Uji Terima", "name": "BoQ akhir"},
        {"kategori": "Lampiran Uji Terima", "name": "Hasil Capture"},
        {"kategori": "Lampiran Uji Terima", "name": "Evidence Photo"}
    ],
    "BAUT-I": [
        {"kategori": "BA Uji Terima dan Laporan Uji Terima", "name": "Judul BAUT"},
        {"kategori": "BA Uji Terima dan Laporan Uji Terima", "name": "Daftar Hadir"},
        {"kategori": "Permintaan Uji Terima Mitra", "name": "Surat Permintaan Uji Terima dari Mitra"},
        {"kategori": "Pelaksanaan Uji Terima", "name": "SK/Penunjukan Pelaksanaan Uji Terimc♠a"},
        {"kategori": "Pelaksanaan Uji Terima", "name": "Nota Dinas Pelaksanaan Uji Terima"},
        {"kategori": "Lampiran Uji Terima", "name": "BOQ Uji Terima"},
        {"kategori": "Lampiran Uji Terima", "name": "Foto Kegiatan Uji Terima"},
        {"kategori": "Lampiran Uji Terima", "name": "Foto Material terpasang sesuai BOQ"},
        {"kategori": "Lampiran Uji Terima", "name": "Foto Roll Meter / Fault Locator"},
        {"kategori": "Lampiran Uji Terima", "name": "Foto Pengukuran OPM"},
        {"kategori": "Lampiran Uji Terima", "name": "Form OPM"},
        {"kategori": "Lampiran Uji Terima", "name": "File PDF OTDR"},
        {"kategori": "Lampiran Uji Terima", "name": "BA Lapangan"}
    ]
}

def render_summary(score, level, results):
    html = """
    <style>
        .center-text { text-align: center; color: white; }
        table.custom-table {
            border-collapse: collapse;
            width: 100%;
            margin-top: 20px;
            font-family: Arial, sans-serif;
        }
        table.custom-table th, table.custom-table td {
            border: 1px solid #ccc;
            padding: 10px;
            font-size: 14px;
            vertical-align: middle;
            color: white;
        }
        table.custom-table th {
            background-color: #f2f2f2;
            color: black;
        }
        .ok-check { color: #28a745; font-weight: bold; }
        .nok-check { color: #dc3545; font-weight: bold; }
        .page-info { color: #17a2b8; font-size: 12px; font-style: italic; }
    </style>

    <table class='custom-table'>
        <thead>
            <tr>
                <th rowspan="2">No.</th>
                <th rowspan="2">ITEM YG DI PERIKSA</th>
                <th colspan="2">STATUS</th>
                <th rowspan="2">KETERANGAN</th>
            </tr>
            <tr>
                <th>OK</th>
                <th>NOK</th>
            </tr>
        </thead>
        <tbody>
    """

    category_counts = {}
    for item in results:
        cat = item['kategori']
        category_counts[cat] = category_counts.get(cat, 0) + 1

    kategori_counter = {}
    no = 1
    for item in results:
        kategori = item['kategori']
        item_name = item['name']
        status = item['status']
        keterangan = item['keterangan']

        ok_html = '<span class="ok-check">✔</span>' if status == 'OK' else ''
        nok_html = '<span class="nok-check">✔</span>' if status == 'TIDAK OK' else ''

        rowspan = category_counts[kategori] if kategori not in kategori_counter else 0
        kategori_counter[kategori] = True
        
        html += "<tr>"
        if rowspan:
            html += f"<td rowspan='{rowspan}'>{no}</td>"
            no += 1

        html += f"<td>{item_name}</td>"
        html += f"<td>{ok_html}</td>"
        html += f"<td>{nok_html}</td>"
        
        # Enhanced keterangan dengan info halaman
        keterangan_with_page = keterangan
        if 'halaman' in item and item['halaman']:
            pages_str = ', '.join(map(str, item['halaman']))
            keterangan_with_page += f'<br><span class="page-info">📄 Hal: {pages_str}</span>'
        
        html += f"<td>{keterangan_with_page}</td>"
        html += "</tr>"

    html += """
        </tbody>
    </table>
    """

    components.html(html, height=600, scrolling=True)
# Paket Dokumen Penelitian Skripsi

**Sistem Informasi Absensi Siswa Berbasis Web Mobile dengan Verifikasi Wajah Menggunakan YuNet dan SFace**
Studi kasus: SMPI Bina Cendekia Aqwam — snapshot 23 November 2026, commit `f821ab1`.

Paket ini berisi draf naskah skripsi, data penelitian, referensi, dan alat untuk membangun ulang dokumen. Dokumen disusun dalam bahasa Indonesia dengan gaya sitasi APA 7. Semua klaim fitur, algoritma, dan tech stack diverifikasi terhadap kode/konfigurasi pada snapshot, bukan hanya terhadap dokumentasi lama.

## Berkas utama

| Berkas | Isi |
|---|---|
| `Skripsi_Absensi_SMPI_Bina_Cendekia_Aqwam.docx` | Naskah utama ±83 halaman: BAB I–V, daftar pustaka, Lampiran A–K |
| `Matriks_Data_Penelitian_Absensi_SMPI_Bina_Cendekia_Aqwam.xlsx` | 10 sheet data penelitian, filter, validasi, kalkulator metrik |
| `referensi.bib` | 74 entri BibTeX untuk Zotero/Mendeley |
| `naskah-skripsi.md` | Sumber Markdown gabungan (dihasilkan dari folder `content/`) |
| `preview-skripsi.pdf` | Pratinjau PDF untuk pemeriksaan layout; TOC belum diperbarui |
| `content/*.md` | Sumber naskah per bagian |
| `tools/research_data.py` | Basis fakta: fitur, algoritma, stack, entitas, referensi |
| `tools/build_docs.py` | Generator DOCX, XLSX, dan BibTeX |
| `tools/make_figures.py` | Generator 6 diagram dengan Pillow |
| `tools/validate_package.py` | Pemeriksaan struktur dan konsistensi paket |

## Cara memakai

1. Buka DOCX di Microsoft Word.
2. Saat diminta memperbarui field, pilih **Yes**; jika tidak muncul, klik kanan pada Daftar Isi lalu **Update Field > Update entire table**.
3. Ganti placeholder kuning: `Nama Mahasiswa`, `NIM`, `Program Studi`, `Fakultas`, `Nama Universitas`, `Dosen Pembimbing`, `Kota`, `Bulan`.
4. Sesuaikan halaman judul, margin, dan sistematika dengan pedoman skripsi kampus. Dokumen ini memakai A4, margin 4-4-3-3 cm, Times New Roman 12, spasi 1,5.
5. Isi template hasil (Tabel 4.7–4.9 dan sheet `08_Hasil`) hanya setelah pengujian dilakukan.

## Status data

| Label | Arti |
|---|---|
| Terimplementasi | Ada di kode/konfigurasi snapshot |
| Terimplementasi (web) | Ada di antarmuka web, bukan aplikasi native |
| Dokumentasi internal | Angka/klaim dari dokumen internal; belum diukur ulang |
| Belum diukur | Wajib diisi dari eksperimen; tidak boleh diisi angka rekaan |
| Direncanakan | Belum ada implementasi pada snapshot |

Angka statis snapshot: **84 route API**, **18 tabel**, **11 migrasi**, **24 halaman**, **16 komponen**, **5 hook**, **113 fungsi tes pytest**, **15 tes unit frontend**, **38 tes Playwright**, **±7.399 baris backend**, **±13.239 baris frontend**.

Data yang **belum** tersedia: dataset wajah, hasil FAR/FRR/EER, latensi terukur, skor SUS, dan tingkat kelulusan black-box. Dokumen menyediakan protokol dan template, bukan hasil palsu.

## Ringkasan isi naskah

- **BAB I** — latar belakang, identifikasi masalah, rumusan masalah, tujuan, batasan, manfaat, sistematika.
- **BAB II** — sistem informasi absensi, sesi KBM, biometrik wajah, pipeline, YuNet, SFace, cosine similarity, pgvector/HNSW, quality gate, arsitektur web, JWT/RBAC, QR/PDF, UU PDP, R&D/prototype, pengujian, penelitian terdahulu, kerangka pemikiran.
- **BAB III** — metode R&D/prototype, subjek/sampel, instrumen, prosedur, perancangan, pengujian fungsional/akurasi/usability/keamanan, analisis data, etika, jadwal.
- **BAB IV** — gambaran objek, kebutuhan, arsitektur, tech stack, model data, API, implementasi fitur/algoritma, hasil pengujian (template), pembahasan, keterbatasan.
- **BAB V** — kesimpulan dan saran.
- **Lampiran A–K** — matriks fitur (40), algoritma (19), NFR (14), entitas (18), API, black-box (30), SUS/consent, judul (6), buku (35), documentation drift, peta sumber data.

## Rekomendasi judul

Rekomendasi utama:

> **Rancang Bangun Sistem Informasi Absensi Siswa Berbasis Web Mobile dengan Verifikasi Wajah Menggunakan YuNet dan SFace (Studi Kasus: SMPI Bina Cendekia Aqwam)**

Alternatif: fokus eksperimen algoritma, fokus sistem informasi, fokus akurasi/latensi, fokus UU PDP, atau fokus usability. Enam opsi lengkap ada di Lampiran H.

## Referensi dan regulasi

Daftar pustaka memuat 74 entri (35 buku, 21 artikel/standar, 12 regulasi, 6 dokumentasi resmi). Regulasi yang dipakai sebagai acuan berlaku:

- **Permendiktisaintek No. 39 Tahun 2025** tentang Penjaminan Mutu Pendidikan Tinggi, yang menggantikan Permendikbudristek No. 53 Tahun 2023.
- **Permendikdasmen No. 13 Tahun 2025** tentang perubahan kurikulum.
- **UU No. 27 Tahun 2022** tentang Pelindungan Data Pribadi.
- **UU No. 1 Tahun 2024** tentang perubahan kedua UU ITE.
- **PP No. 57 Tahun 2021** dan **PP No. 4 Tahun 2022** tentang Standar Nasional Pendidikan.
- **Permendikbud No. 17 Tahun 2010** tentang Pencegahan dan Penanggulangan Plagiat.
- **Permendikbudristek No. 18 Tahun 2021** tentang Pembakuan dan Kodifikasi Kaidah Bahasa Indonesia (EYD V).

Pedoman penulisan skripsi kampus **belum diketahui** dan sengaja tidak dikarang. Gunakan placeholder serta sesuaikan format dengan pedoman resmi program studi.

## Membangun ulang

Dari root repo:

```bash
PY=/Users/nizar/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/bin/python3
$PY docs/skripsi/tools/make_figures.py
$PY docs/skripsi/tools/build_docs.py
$PY docs/skripsi/tools/validate_package.py
```

Untuk memperbarui cache rumus XLSX, gunakan `office_recalculate` (jika tersedia) lalu salin hasilnya ke path workbook. DOCX dibuat dengan `python-docx`; PDF pratinjau dibuat dengan `office_convert`.

## Batasan

- Naskah adalah **draf kerja**, bukan skripsi final.
- Hasil akurasi, latensi, dan usability belum diukur.
- Format kampus, halaman judul, dan pernyataan keaslian belum disesuaikan.
- TOC di PDF pratinjau belum diperbarui; DOCX meminta Word memperbarui field saat dibuka.
- Tidak ada data siswa, foto wajah, kredensial, sertifikat, atau isi backup di paket ini.
- Temuan perbedaan dokumentasi vs kode ada di Lampiran J; kode tetap menjadi sumber kebenaran.

# LAMPIRAN A MATRIKS FITUR

Lampiran ini memuat inventaris fitur yang diturunkan dari kode dan konfigurasi. Kolom “Status” membedakan fitur yang terimplementasi, yang hanya tersedia di web, dan yang masih direncanakan. Status ringkas: **Ya** = terimplementasi, **Web** = hanya tersedia di web, **Rencana** = belum diimplementasikan. Bukti uji rinci untuk setiap fitur tersedia pada sheet `01_Fitur` di workbook XLSX.

Tabel A.1 Matriks fitur sistem

{{FEATURES}}

Sumber: analisis kode, route, dan tes pada snapshot 23 November 2026.

Catatan: fitur F-39 adalah fitur antarmuka web; aplikasi mobile native, CBT, liveness, auto-close, dan offline pada F-40 belum diimplementasikan. Klaim “terimplementasi” berarti kode tersedia, bukan berarti seluruh skenario telah lulus pengujian lapangan.

# LAMPIRAN B MATRIKS ALGORITMA

Lampiran ini merangkum algoritma yang digunakan, input/output, parameter, sumber kode, dan risiko. Parameter numerik mengacu pada nilai default konfigurasi; nilai dapat berubah melalui variabel lingkungan.

Tabel B.1 Matriks algoritma dan parameter

{{ALGORITHMS}}

Sumber: `app/core/face.py`, `app/services/*.py`, `app/api/*.py`, dan konfigurasi frontend.

# LAMPIRAN C KEBUTUHAN NON-FUNGSIONAL

Tabel C.1 Kebutuhan non-fungsional

{{NFRS}}

Sumber: PRD internal, konfigurasi, dan analisis kode, 2026.

# LAMPIRAN D SKEMA DATA

Tabel D.1 Entitas dan kolom kunci

{{ENTITIES}}

Sumber: `apps/backend/app/models.py` dan migrasi Alembic 0001–0011.

# LAMPIRAN E API

Tabel E.1 Sebaran metode API

{{ROUTE_METHODS}}

Tabel E.2 Ringkasan route per router

{{ROUTES_SUMMARY}}

Sumber: ekstraksi AST dari `apps/backend/app/api/*.py`, 2026.

Daftar 84 route secara lengkap tersedia pada sheet `04_API` di workbook `Matriks_Data_Penelitian_Absensi_SMPI_Bina_Cendekia_Aqwam.xlsx`. Tabel di lampiran ini sengaja diringkas agar naskah tidak didominasi oleh daftar endpoint.

# LAMPIRAN F SKENARIO UJI BLACK-BOX

Tabel F.1 Skenario pengujian black-box

{{BLACKBOX}}

Sumber: disusun dari aturan bisnis dan tes yang tersedia, 2026.

Setiap skenario harus diisi status “Lulus”, “Gagal”, “Belum diukur”, atau “Blocked”. Bukti dapat berupa tangkapan layar, log, atau berkas hasil ekspor. Skenario yang gagal harus disertai catatan penyebab dan tindakan perbaikan.

# LAMPIRAN G INSTRUMEN SUS DAN PERSETUJUAN

## G.1 Kuesioner System Usability Scale

Tabel G.1 Pernyataan SUS

| No | Pernyataan | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| 1 | Saya ingin sering menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 2 | Saya merasa sistem ini terlalu rumit. | □ | □ | □ | □ | □ |
| 3 | Saya merasa sistem ini mudah digunakan. | □ | □ | □ | □ | □ |
| 4 | Saya membutuhkan bantuan teknis untuk menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 5 | Saya merasa fitur-fitur sistem ini berjalan dengan baik. | □ | □ | □ | □ | □ |
| 6 | Saya merasa terlalu banyak ketidakkonsistenan pada sistem ini. | □ | □ | □ | □ | □ |
| 7 | Saya membayangkan kebanyakan orang akan cepat belajar menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 8 | Saya merasa sistem ini sangat canggung untuk digunakan. | □ | □ | □ | □ | □ |
| 9 | Saya merasa percaya diri ketika menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 10 | Saya perlu belajar banyak hal sebelum bisa menggunakan sistem ini. | □ | □ | □ | □ | □ |

Sumber: Brooke (1996), diterjemahkan ke bahasa Indonesia.

Keterangan skala: 1 = sangat tidak setuju, 2 = tidak setuju, 3 = netral, 4 = setuju, 5 = sangat setuju.

## G.2 Cara Menghitung Skor SUS

Untuk pernyataan ganjil (1, 3, 5, 7, 9), skor kontribusi = nilai − 1. Untuk pernyataan genap (2, 4, 6, 8, 10), skor kontribusi = 5 − nilai. Jumlahkan seluruh skor kontribusi, lalu kalikan 2,5. Rentang skor akhir adalah 0–100.

## G.3 Lembar Persetujuan Orang Tua/Wali

Saya yang bertanda tangan di bawah ini menyatakan bahwa saya adalah orang tua/wali dari siswa peserta penelitian. Saya telah menerima penjelasan mengenai tujuan, manfaat, risiko, dan mekanisme penelitian. Saya memahami bahwa data wajah akan diubah menjadi embedding dan foto mentah tidak akan disimpan. Saya memberikan persetujuan untuk pengambilan data wajah anak saya, dengan hak untuk menarik persetujuan kapan saja tanpa konsekuensi akademik.

Nama orang tua/wali: ______________________________

Nama siswa: ______________________________

Tanggal: ______________________________

Tanda tangan: ______________________________

## G.4 Lembar Asent Siswa

Saya telah diberi penjelasan tentang penelitian ini. Saya memahami bahwa wajah saya akan dipindai untuk keperluan penelitian dan bahwa saya dapat berhenti kapan saja. Saya bersedia ikut serta.

Nama siswa: ______________________________

Tanggal: ______________________________

Tanda tangan: ______________________________

# LAMPIRAN H REKOMENDASI JUDUL SKRIPSI

Tabel H.1 Rekomendasi judul dan pertimbangannya

{{TITLES}}

Sumber: disusun penulis berdasarkan cakupan artefak dan ketersediaan data, 2026.

Judul utama yang direkomendasikan adalah nomor 1 karena mencakup artefak, algoritma, dan evaluasi. Judul nomor 2 dan 4 lebih cocok bila peneliti ingin menekankan eksperimen akurasi. Judul nomor 3 lebih cocok untuk program studi Sistem Informasi yang menekankan proses bisnis. Judul nomor 5 cocok bila peneliti ingin memperdalam aspek hukum dan privasi. Judul nomor 6 cocok bila peneliti ingin menekankan usability dan metrik kinerja.

# LAMPIRAN I DAFTAR BUKU REFERENSI

Tabel I.1 Daftar buku referensi dan prioritas baca

{{BOOKS}}

Sumber: disusun penulis, 2026.

Daftar ini bukan daftar pustaka lengkap. Daftar pustaka lengkap ada pada bagian Daftar Pustaka dan mencakup artikel jurnal, regulasi, serta dokumentasi teknis. Buku pada tabel di atas dipilih karena relevan dengan metode, arsitektur, computer vision, usability, atau penulisan akademik.

# LAMPIRAN J TEMUAN DOCUMENTATION DRIFT

Tabel J.1 Perbedaan dokumentasi dan implementasi

{{DRIFT}}

Sumber: verifikasi silang dokumen dan kode, 23 November 2026.

Temuan ini penting untuk penelitian yang menggunakan repo sebagai objek. Dokumentasi tidak boleh dijadikan satu-satunya sumber klaim. Setiap klaim harus diverifikasi pada kode, konfigurasi, atau hasil uji. Temuan juga menunjukkan bahwa pemeliharaan dokumentasi perlu menjadi bagian dari proses pengembangan, bukan aktivitas akhir.

# LAMPIRAN K PETA SUMBER DATA

Tabel K.1 Peta sumber data utama

| Berkas | Isi | Bagian naskah |
|---|---|---|
| `apps/backend/app/core/face.py` | Deteksi, quality gate, embedding, fallback rotasi | BAB II, IV |
| `apps/backend/app/services/face_attendance.py` | Matching, bulk, record | BAB II, IV |
| `apps/backend/app/services/face_enrollment.py` | Enrollment, deduplikasi, audit | BAB IV |
| `apps/backend/app/services/attendance_records.py` | Status, idempotensi, sesi | BAB II, IV |
| `apps/backend/app/api/attendance.py` | Route sesi, absensi, wajah, ujian | BAB IV |
| `apps/backend/app/api/reports.py` | Laporan dan ekspor | BAB IV |
| `apps/backend/app/services/student_cards.py` | PDF CR80, QR | BAB II, IV |
| `apps/backend/app/api/teacher_attendance.py` | Absensi guru dan jaringan | BAB IV |
| `apps/backend/app/deps.py` | IP, CIDR, trust proxy | BAB IV |
| `apps/frontend/src/hooks/useAttendanceFaceScan.ts` | Scan frame, FPS, latensi | BAB IV |
| `apps/frontend/src/lib/face-guidance/*` | Panduan kamera, metrik | BAB II, IV |
| `apps/frontend/src/pages/attendance/face.tsx` | Alur absensi wajah | BAB IV |
| `docs/face-attendance.md` | Panduan operasional wajah | BAB II, IV |
| `docs/architecture_and_database_schema.md` | Skema dan aturan data | BAB II, IV |
| `docs/fastapi_endpoints_specification.md` | Spesifikasi API | BAB IV |
| `docs/prd-absensi-wajah-mobile-guru.md` | Target dan KPI | BAB III |
| `docs/prd-buka-tutup-sesi-absensi-mobile.md` | State machine sesi | BAB II |
| `docs/ANALISIS_InsightFace.md` | Analisis historis InsightFace | Lampiran J |
| `docker-compose.yml`, `nginx/default.conf` | Deployment | BAB IV |
| `requirements*.txt`, `package.json` | Tech stack | BAB IV |

Sumber: disusun penulis, 2026.

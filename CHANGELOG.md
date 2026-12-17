# Changelog

Semua perubahan penting pada **Absensi Siswa SMPI Bina Cendekia Aqwam**
didokumentasikan di file ini.

Format mengikuti [Keep a Changelog](https://keepachangelog.com/id/1.1.0/) dan
versi mengikuti [Semantic Versioning 2.0.0](https://semver.org/lang/id/).
Versi database dilacak terpisah oleh revisi Alembic; setiap rilis mencatat
Alembic head yang wajib dijalankan.

## [Unreleased]

## [1.4.0] - 2026-12-18

### Added

- Tab Pembahasan/Materi dan Nilai Harian (Pengetahuan/Keterampilan) pada sesi
  absensi KBM. Nilai kosong dapat disimpan tanpa dianggap nol.
- Input Nilai Ujian untuk Mid Semester dan Ujian Semester, mengikuti scope
  kelas/mapel E-Rapor serta penguncian rapor FINAL. Mid Semester tidak memiliki
  cetak.
- Periode semester bertanggal, komposisi nilai berversi dengan centang sumber
  dan bobot, pratinjau dampak, serta perhitungan Pengetahuan/Keterampilan/Nilai
  Semester di server.
- Dasbor Akademik: ringkasan UAS, siswa dengan capaian baik/perlu peningkatan,
  dan indikator kehadiran (hari alpha, terlambat, indikasi bolos).

### Changed

- Saat komposisi nilai aktif, input nilai akhir manual dinonaktifkan dan
  ditolak server; nilai rapor dihitung dari komponen.
- Rapor FINAL menyimpan snapshot komponen, bobot, dan versi skema. Perubahan
  sumber, bobot, atau koreksi absensi tidak mengubah rapor FINAL.
- Penyimpanan nilai komponen dan finalisasi diserialisasi dengan penguncian
  baris rapor agar nilai tidak berubah setelah final.
- Nilai manual DRAFT yang digantikan komposisi tetap disimpan di
  `grade_breakdown.legacy_manual` untuk jejak audit.

### Database

- Migrasi `0025_grade_composition` menambahkan `academic_terms`,
  `assessment_schemes`, `assessment_scores`, `session_daily_grades`, kolom
  materi sesi, serta snapshot komposisi pada rapor.
- Alembic head: `0025_grade_composition` (25 migrasi).

### Tests

- Tes backend untuk rumus, kelengkapan komponen, versi skema, penguncian
  rapor, akses guru, snapshot final, dan dasbor.
- Playwright E2E untuk materi sesi, nilai harian, input Mid/UAS, komposisi
  nilai, pratinjau dampak, perpindahan konteks, dan dasbor akademik.

## [1.3.0] - 2026-12-14

### Added

- Snapshot ukuran kertas, dimensi, dan margin pada setiap rapor saat
  finalisasi. Cetak ulang rapor FINAL tidak lagi berubah ketika pengaturan
  tahun ajaran diubah.
- Audit log perubahan Pengaturan E-Rapor: aktor, waktu, nilai lama/baru, dan
  jumlah rapor DRAFT yang terpengaruh. Riwayat terbaru tampil di halaman
  Pengaturan E-Rapor.
- Preview dampak sebelum menerapkan: jumlah DRAFT/FINAL, rapor DRAFT tanpa KKM,
  tanpa nilai akhir, atau tanpa komponen Pengetahuan/Keterampilan, beserta
  peringatan validasi.
- Mode rapor dikunci per tahun ajaran. Override mode per kartu dihapus dari UI
  dan diabaikan oleh API untuk rapor DRAFT.
- Tahun ajaran baru otomatis mewarisi pengaturan kertas, margin, dan mode dari
  tahun ajaran sebelumnya.
- Cetak batch menolak campuran rapor dengan snapshot kertas berbeda agar semua
  halaman dalam satu PDF konsisten.

### Changed

- Halaman Rapor menampilkan mode sebagai field terkunci, bukan selector.
- `PUT /erapor/cards/{student_id}` tidak lagi mengubah mode kartu; mode
  mengikuti pengaturan tahun ajaran.
- `POST /erapor/settings/preview` dan `GET /erapor/settings/history`
  ditambahkan untuk Admin.
- `erapor_settings_audit` menyimpan riwayat perubahan pengaturan.
- Detail PDF FINAL memakai snapshot kertas kartu, bukan pengaturan tahun
  terbaru.

### Database

- Migrasi `0021_erapor_snapshots` menambahkan kolom snapshot kertas pada
  `report_cards`, tabel audit, dan backfill snapshot untuk rapor FINAL lama.
- Alembic head: `0021_erapor_snapshots` (21 migrasi).

### Tests

- Tes snapshot FINAL, audit log, preview, clone tahun ajaran, dan kunci mode.
- E2E memverifikasi mode terkunci setelah pengaturan diterapkan.

## [1.2.0] - 2026-12-14

### Added

- Halaman **Pengaturan E-Rapor** di sub-menu E-Rapor untuk mengatur ukuran
  kertas, margin, dan mode rapor **per tahun ajaran**.
- Tabel `erapor_settings` dengan satu konfigurasi per tahun ajaran; tahun lama
  diisi otomatis dari pengaturan kertas sekolah dan mode rapor yang paling
  banyak dipakai pada rapor tahun tersebut.
- Endpoint Admin `GET/PUT /api/v1/erapor/settings?academic_year_id=...` yang
  mengembalikan konfigurasi, jumlah rapor DRAFT, dan metadata perubahan.
- Konfirmasi/warning sebelum menerapkan: jumlah rapor DRAFT pada tahun itu
  akan diubah, sedangkan mode dan nilai rapor FINAL tidak diubah.
- PDF rapor memakai pengaturan kertas dan margin tahun ajaran rapor.

### Changed

- `GET /erapor/profile` dan `GET /erapor/context` menerima
  `academic_year_id`; tanpa parameter memakai tahun ajaran aktif.
- `GET/PUT /erapor/paper-settings` tetap tersedia sebagai jalur kompatibilitas
  untuk mengubah kertas/margin satu tahun tanpa mengubah mode.
- Saat mode tahun ajaran berubah, semua rapor DRAFT pada tahun itu diubah ke
  mode baru; nilai akhir dan predikatnya dihitung ulang dari komponen yang ada.
- `alembic/env.py` memakai `transaction_per_migration=True` agar nilai enum
  yang ditambahkan migrasi lama sudah ter-commit saat migrasi berikutnya
  memakainya.

### Database

- Migrasi `0020_erapor_settings` membuat tabel konfigurasi per tahun ajaran
  dan mengisi data awal untuk tahun ajaran yang sudah ada.
- Alembic head: `0020_erapor_settings` (20 migrasi).

### Tests

- Tes service/API untuk isolasi per tahun, pembaruan hanya DRAFT, seeding
  migrasi, dan validasi kertas.
- E2E untuk halaman Pengaturan E-Rapor, warning/konfirmasi, dan perubahan mode
  rapor DRAFT.

## [1.1.0] - 2026-12-14

### Changed

- Predikat E-Rapor kini dihitung dari KKM mapel, bukan ambang tetap:
  **A ≥ KKM + 10, B ≥ KKM, C ≥ KKM − 10, D < KKM − 10**. Berlaku untuk mode
  KKM, K13, dan Kurikulum Merdeka.
- Jika KKM belum diisi, server memakai fallback lama **A ≥ 90, B ≥ 80,
  C ≥ 70, D < 70**.
- Predikat dihitung ulang saat finalisasi agar snapshot rapor `FINAL` konsisten.
- Kolom **Predikat** ditambahkan pada tabel E-Rapor KKM di UI Input Nilai,
  halaman Rapor, dan PDF. Kolom **Nilai Huruf** tetap berisi nilai dalam kata.
- `/api/v1/erapor/profile` menambahkan `predicate_rule` (offset KKM + fallback);
  field `predicates` lama dipertahankan untuk kompatibilitas klien.

### Database

- Migrasi `0019_predicate_from_kkm` menghitung ulang predikat rapor `DRAFT`
  berdasarkan KKM (fallback 90/80/70 bila KKM kosong). Rapor `FINAL` tidak
  diubah karena merupakan snapshot historis.
- Alembic head: `0019_predicate_from_kkm` (19 migrasi).

### Tests

- Tes backend untuk batas predikat, KKM desimal, fallback, penyimpanan API,
  `/profile`, dan lebar kolom PDF.
- E2E memverifikasi kolom Predikat pada halaman Input Nilai dan Rapor.

## [1.0.0] - 2026-12-14

Rilis produksi pertama. Aplikasi mencakup absensi harian, absensi KBM/ujian,
absensi guru, verifikasi wajah, kartu pelajar/ujian, laporan, konfigurasi
sekolah, dan E-Rapor untuk Admin serta Guru.

Alembic head: `0018_report_paper_settings` (18 migrasi).

### Added

- Autentikasi JWT access token + refresh cookie, logout, profil pengguna, ganti
  password, dan RBAC Admin/Guru pada seluruh halaman dan endpoint.
- Master data tahun ajaran, pengguna, guru, mata pelajaran (kategori, urutan,
  KKM default), ekstrakurikuler, rombel (tingkat kelas), dan siswa (NIS, NISN,
  orang tua/wali, foto).
- Konfigurasi sekolah: identitas, logo, NPSN, visi/misi, kontak, tempat rapor,
  serta riwayat kepala sekolah dengan rentang tanggal.
- Jadwal mapel mingguan dengan rombel gabungan dan jadwal istirahat, periode
  ujian, dan jadwal ujian.
- Absensi harian datang/pulang, sesi KBM buka/tutup, absensi ujian, dan absensi
  guru dengan pembatasan jaringan sekolah serta toleransi keterlambatan.
- Verifikasi wajah guru/siswa: enrollment dari kamera, unggah foto, dan massal;
  verifikasi tunggal dan absensi wajah grup; panduan framing/kualitas wajah
  realtime di perangkat. Template wajah disimpan sebagai embedding 128-d
  (pgvector + OpenCV SFace/YuNet), bukan foto mentah.
- Kartu pelajar dan kartu ujian CR80 dengan QR code, pratinjau, unduh satuan,
  dan PDF batch.
- Laporan absensi harian, kelas, dan ujian dalam PDF dan Excel.
- E-Rapor Admin dengan mode KKM, K13, dan Kurikulum Merdeka; finalisasi dan
  pembukaan kembali; catatan wali kelas; kehadiran; ekstrakurikuler; aspek
  kepribadian; serta unduh PDF satuan/batch.
- E-Rapor Guru dengan scope wali kelas, guru mapel, dan peran gabungan; nilai
  hanya dapat diubah pada kelas/mapel yang menjadi hak guru dan ditolak setelah
  rapor difinalisasi.
- Pengaturan kertas rapor (A4, F4, atau ukuran kustom 200–330 × 200–500 mm) dan
  margin (Normal, Narrow, Moderate) per sekolah.
- Endpoint publik `GET /api/v1/version` dan kolom `version` pada `/health` untuk
  memverifikasi versi aplikasi, build, dan revisi database.
- Label versi aplikasi pada halaman login dan sidebar.
- Versioning SemVer dengan sumber tunggal `VERSION`, skrip
  `scripts/version.py`, `CHANGELOG.md`, dan workflow rilis berbasis tag.
- `docker-compose.prod.yml`, konfigurasi nginx HTTPS produksi, generator
  sertifikat intranet, healthcheck container, dan metadata OCI pada image.

### Changed

- PDF E-Rapor memakai pengaturan kertas sekolah; fallback otomatis A4 ke F4
  pada rilis sebelumnya diganti konfigurasi eksplisit (migrasi
  `0018_report_paper_settings`).
- Docker image backend dan frontend menyertakan label OCI, versi build, commit,
  dan tanggal build; healthcheck bawaan ditambahkan.
- Workflow CI dipisahkan: push branch menjalankan tes, push tag menjalankan
  verifikasi rilis, build image, E2E, dan publikasi GitHub Release.
- Dokumentasi deployment, E2E, arsitektur, dan spesifikasi API diperbarui untuk
  fitur E-Rapor dan versioning.

### Security

- Cookie refresh memakai `Secure` dan `HttpOnly`; CORS dibatasi ke origin
  aplikasi.
- Absensi guru hanya menerima request dari jaringan sekolah (CIDR/IP server).
- Database, backend, dan frontend tidak mempublikasikan port ke host pada
  Compose produksi; hanya nginx yang membuka 80/443.
- Rahasia produksi dibaca dari `.env.production` (tidak di-commit); contoh
  konfigurasi menyediakan nilai placeholder yang wajib diganti.

### Database

- Seluruh 18 migrasi Alembic tersedia, berurutan dari `0001_initial` sampai
  `0018_report_paper_settings`.
- Compose produksi menjalankan `alembic upgrade head` melalui service `migrate`
  sebelum backend dinyalakan.

[Unreleased]: https://github.com/ganggas95/absensi-sekolah/compare/v1.4.0...HEAD
[1.4.0]: https://github.com/ganggas95/absensi-sekolah/releases/tag/v1.4.0
[1.3.0]: https://github.com/ganggas95/absensi-sekolah/releases/tag/v1.3.0
[1.2.0]: https://github.com/ganggas95/absensi-sekolah/releases/tag/v1.2.0
[1.1.0]: https://github.com/ganggas95/absensi-sekolah/releases/tag/v1.1.0
[1.0.0]: https://github.com/ganggas95/absensi-sekolah/releases/tag/v1.0.0

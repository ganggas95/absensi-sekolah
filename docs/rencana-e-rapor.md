# Rencana Feature E-Rapor (Input Nilai oleh Admin dan Guru)

**Status: MVP IMPLEMENTED + GURU SCOPED + REKAP WALI KELAS** — backend dan frontend admin sudah tersedia dengan migrasi `0013_erapor`/`0014_erapor_headmaster_backfill`/`0015_kkm_rapor`/`0016_ekstrakurikuler`, pengujian backend, dan E2E. Input nilai oleh **guru** sudah ditambahkan dengan scope wali kelas/guru mapel tanpa migrasi baru. Wali kelas juga dapat mengisi kehadiran, kepribadian, dan catatan melalui halaman **Rekap Wali Kelas** hanya untuk kelas yang ditugaskan sebagai wali, me-review PDF rapor sebelum finalisasi, serta me-review beberapa rapor berurutan dalam satu antrean. Admin dapat memakai modal review yang sama. Rekap kehadiran masih manual. Fitur lanjutan (impor Excel, rekap kehadiran otomatis, riwayat penempatan siswa, portal orang tua) masih di luar MVP. Finalisasi (termasuk finalisasi massal per rombel) tetap dilakukan oleh Admin.

**Tanggal disusun:** 2 Desember 2026
**Pembaruan:** Master **Ekstrakurikuler per tahun ajaran**, tempat rapor global, nama orang tua dari data siswa, dan tanggal rapor dari finalisasi ditambahkan melalui migrasi `0016_ekstrakurikuler`. Template **KKM** satu halaman (A4/F4 sesuai pengaturan kertas; sesuai rapor sekolah: yayasan/akreditasi, NIS, kelas, KKM, nilai angka/huruf, deskripsi capaian, total/rata-rata/peringkat, ekstrakurikuler, kepribadian, absensi, tanda tangan) ditambahkan melalui migrasi `0015_kkm_rapor`. Mode K13/Merdeka tetap tersedia. PRD mobile Guru & Wali Kelas tersedia di [PRD E-Rapor Guru & Wali Kelas Mobile](prd-erapor-guru-wali-kelas-mobile.md); versi input nilai sebelumnya ada di [PRD Input Nilai E-Rapor Mobile](prd-erapor-guru-mobile.md).
**Cakupan:** aplikasi Absensi Siswa SMPI Bina Cendekia Aqwam (monorepo FastAPI + Next.js)

---

## 1. Ringkasan eksekutif

Hasil pemeriksaan repo: **feature E-Rapor belum ada sama sekali**. Tidak ditemukan tabel nilai/rapor, model, endpoint, halaman, maupun tipe frontend. Yang sudah tersedia adalah fondasi yang mendukung: RBAC Admin/Guru, tahun ajaran, rombel, siswa, mata pelajaran, jadwal KBM, absensi per sesi, generator PDF (`reportlab`), dan ekspor Excel (`openpyxl`).

Rekomendasi MVP:

- Modul E-Rapor **khusus Admin**.
- Dua tabel baru: `report_cards` dan `report_card_subjects`.
- Sekitar 13 endpoint di `/api/v1/erapor`.
- Dua halaman utama: Input Nilai dan Rapor Siswa.
- PDF rapor A4 satuan dan batch.
- Status `DRAFT` → `FINAL`; rapor final terkunci dan hanya Admin yang dapat membuka kembali.

Setiap tahun ajaran memiliki **dua periode rapor terpisah**: **Semester Ganjil** dan **Semester Genap**. Masing-masing memiliki rapor, nilai, finalisasi, dan cetak sendiri.

Fitur **Konfigurasi Sekolah** (nama, alamat, logo, NPSN, riwayat kepala sekolah, visi/misi) direncanakan terpisah di `docs/rencana-konfigurasi-sekolah.md` dan menjadi sumber identitas PDF. Fitur ini sebaiknya selesai sebelum tahap PDF E-Rapor.

**Tingkat kesulitan MVP: Sedang–Tinggi (4/5).** Estimasi **20–27 person-days** untuk satu full-stack developer (±4–5 minggu kalender termasuk review dan buffer). Kesulitan terbesar bukan database, melainkan keputusan format rapor resmi (K13 vs Kurikulum Merdeka), UX input nilai massal, dan tata letak PDF resmi.

> **Kesimpulan:** fitur layak dibangun tanpa infrastruktur baru. Tidak ada dependensi teknis yang menghalangi. Risiko utama bersifat produk dan tata kelola, bukan algoritma.

---

## 2. Tujuan dan kriteria sukses

### Tujuan

1. Admin dapat menyimpan nilai per siswa, per mata pelajaran, per tahun ajaran, dan semester.
2. Admin dapat melihat rapor lengkap seorang siswa, mengisi catatan wali kelas dan ringkasan kehadiran, lalu memfinalisasi dan mencetaknya.
3. Guru dapat mengisi nilai sesuai penugasan: wali kelas untuk semua mapel di kelasnya, guru mapel untuk mapel yang diampu di kelas yang dijadwalkan (dengan fallback bila mapel belum dijadwalkan).
4. Nilai tersimpan terpusat di server, tervalidasi, dan tidak dapat diubah setelah rapor difinalisasi tanpa dibuka kembali oleh Admin.
5. Skema siap dikembangkan ke portal orang tua dan impor Excel tanpa membongkar model data.

### Kriteria sukses

- Satu siswa hanya memiliki satu rapor per `(student_id, academic_year_id, semester)`.
- Dalam satu tahun ajaran, seorang siswa dapat memiliki dua rapor: satu untuk Semester Ganjil dan satu untuk Semester Genap; data keduanya terpisah.
- Input nilai satu kelas satu mapel (misalnya 30 siswa) tersimpan dalam satu transaksi dan dapat dimuat ulang persis.
- Nilai di luar 0–100 ditolak dengan pesan jelas; tidak ada penyimpanan parsial.
- Rapor `FINAL` terkunci; Admin dapat `reopen` dengan jejak `updated_by`.
- PDF satuan dan batch dapat diunduh, berformat A4, memuat identitas, nilai, deskripsi, kehadiran, catatan, dan kolom tanda tangan.
- Guru mendapat 403 pada seluruh endpoint `/erapor` dan tidak melihat menu E-Rapor.
- Backend test, Playwright E2E, dan pemeriksaan cetak manual lulus.
- Dokumentasi arsitektur/API/README diperbarui setelah implementasi.

---

## 3. Analisis kondisi saat ini

### 3.1 Aset yang dapat dipakai

| Komponen | Yang sudah ada | Implikasi untuk E-Rapor |
|---|---|---|
| Auth & RBAC | JWT, `current_user`, `require_admin` di `apps/backend/app/deps.py` | Endpoint E-Rapor cukup memakai `require_admin`; UI memakai `AdminLayout adminOnly`. |
| Master data | `academic_years`, `rombels`, `students`, `subjects`, `teachers` di `apps/backend/app/models.py` | Rapor dapat langsung terhubung ke tahun ajaran, rombel, siswa, dan mapel. |
| Jadwal | `schedule_events` KBM/EXAM, termasuk rombel gabungan (`additional_rombels`) | Daftar mapel yang diharapkan dapat diturunkan dari jadwal KBM rombel pada tahun ajaran tersebut. |
| Absensi | `daily_attendances` per sesi jadwal | Berguna untuk bantuan rekap, tetapi bukan “hari absen” resmi; MVP memakai input manual. |
| Ekspor | `reportlab` untuk PDF dan `openpyxl` untuk XLSX di `apps/backend/requirements.txt` | Generator PDF rapor dapat mengikuti pola `apps/backend/app/api/reports.py` dan `apps/backend/app/services/student_cards.py`. |
| Frontend | Pages Router, TanStack Query, `AdminLayout`, `ModalDialog`, CSS per fitur | Halaman E-Rapor dapat mengikuti pola yang ada tanpa menambah library baru. |
| Konfigurasi sekolah | Belum ada; branding masih hardcoded di sidebar/login/kartu/PDF | Direncanakan terpisah di `docs/rencana-konfigurasi-sekolah.md`; menjadi sumber identitas PDF rapor. |
| Pengujian | pytest + Playwright E2E dengan database terpisah | Perlu suite baru `test_erapor*.py` dan `e2e/erapor.spec.ts`. |

### 3.2 Kesenjangan

- Tidak ada tabel nilai/rapor, status finalisasi, atau catatan wali kelas.
- Tidak ada rentang tanggal semester. `academic_years` hanya berisi nama tahun; `exam_periods` khusus ujian. Karena itu rekap kehadiran otomatis belum dapat dihitung akurat untuk satu semester.
- Tidak ada pemetaan kurikulum `rombel ↔ mapel`. MVP menurunkan mapel dari jadwal KBM dan mengizinkan Admin menambah mapel manual.
- Tidak ada riwayat penempatan siswa (`student_enrollments`); `students.rombel_id` hanya posisi saat ini. MVP menyimpan snapshot rombel di rapor; input untuk tahun ajaran lampau yang siswanya sudah pindah rombel menjadi keterbatasan yang diketahui.
- Belum ada konfigurasi sekolah (nama, alamat, logo, NPSN, riwayat kepala sekolah, visi/misi); branding masih hardcoded. Rencana terpisah: `docs/rencana-konfigurasi-sekolah.md`.
- Belum ada akun siswa/orang tua; di luar cakupan.
- Belum ada audit log khusus perubahan nilai; MVP memakai `created_by`/`updated_by` dan status finalisasi.

### 3.3 Kesimpulan kelayakan

Fitur **layak dibangun tanpa infrastruktur baru**. Kompleksitas utama ada di aturan penilaian, UX input massal, dan tata letak PDF resmi. Tidak diperlukan model machine learning, layanan eksternal, atau perubahan arsitektur besar.

---

## 4. Ruang lingkup

### 4.1 MVP

- Input nilai **hanya oleh Admin**.
- Satu tahun ajaran terdiri dari **dua periode rapor**: Semester `GANJIL` dan Semester `GENAP`. Keduanya memiliki data nilai, finalisasi, dan cetak yang terpisah.
- Mode penilaian default **K13**:
  - `knowledge_score` (pengetahuan)
  - `skills_score` (keterampilan)
  - `final_score` (dihitung server)
  - `predicate` (A/B/C/D, dihitung server)
  - `description` (deskripsi capaian)
- Dukungan **Kurikulum Merdeka** per rapor: `final_score` + `description`; kolom pengetahuan/keterampilan tidak ditampilkan. Mode disimpan di rapor agar dokumen lama tidak berubah saat pengaturan kurikulum berubah.
- Input nilai per **rombel + mapel** dalam satu grid; koreksi per siswa melalui editor rapor.
- Ringkasan kehadiran **manual**: `sick_days`, `permission_days`, `absent_days`, plus catatan wali kelas.
- Status `DRAFT` → `FINAL`; rapor final terkunci dan dapat dibuka kembali oleh Admin.
- PDF rapor satuan dan batch per rombel; draft diberi watermark.
- Daftar rapor dengan filter tahun ajaran, semester, rombel, status, dan pencarian siswa.

### 4.2 Di luar cakupan MVP

- Finalisasi, reopen, ekstrakurikuler, dan PDF batch oleh guru (semuanya tetap Admin). Input nilai guru sendiri sudah termasuk scope §4.5; wali kelas dapat mengisi kehadiran, kepribadian, dan catatan serta me-review PDF rapor kelasnya sebelum finalisasi. Bulk Review wali kelas adalah antrean pratinjau berurutan dari PDF satuan yang sudah tersedia: tidak membuat PDF gabungan, tidak memfinalisasi, dan tidak menyimpan status "sudah direview". PDF tunggal dipakai oleh modal review dan tombol unduh; wali kelas hanya dapat mengakses rapor kelasnya sendiri.
- Portal siswa/orang tua dan login siswa.
- Nilai sikap/spiritual/sosial, P5, ekstrakurikuler, ranking, dan rekap lintas semester.
- Rekap kehadiran otomatis dari `daily_attendances` (butuh definisi rentang semester).
- Impor Excel (fase 2), integrasi Dapodik/e-Rapor Kemdikbud, tanda tangan digital/QR verifikasi.
- Riwayat penempatan siswa dan kenaikan kelas otomatis.
- Multi-sekolah (aplikasi single-tenant; konfigurasi sekolah hanya untuk satu sekolah).

### 4.3 Keputusan desain dan asumsi

1. **Satu tahun ajaran = dua periode rapor (Ganjil dan Genap).** Setiap siswa memiliki satu rapor per periode, sehingga maksimal dua rapor per tahun ajaran. Pasangan `(academic_year_id, semester)` menjadi identitas periode; tidak ada tabel periode terpisah pada MVP. Tabel `report_periods` dapat ditambahkan nanti bila butuh tanggal semester atau buka/tutup input.
2. **Rombel harus berasal dari tahun ajaran yang dipilih.** Bila `rombels.academic_year_id` kosong atau berbeda, request ditolak 422 dengan pesan agar Admin memperbaiki master data.
3. **Snapshot identitas disimpan di rapor**: nama siswa, NISN, nama rombel, nama wali kelas, nama kepala sekolah, dan nama mapel. Snapshot diperbarui saat rapor masih `DRAFT`; setelah `FINAL` dibekukan agar cetakan lama tidak berubah.
4. **Urutan mapel mengikuti `subjects.sort_order`**: urutan baku 1–13 (PAI, PPKn, Bahasa Indonesia, Matematika, IPA, IPS, Bahasa Inggris, PJK, Bahasa Arab, Informatika/Design Grafis, Prakarya, Ke-NWDI-an, Ta’limul Muta’allim). Mapel lain ditempatkan setelahnya, dan mapel baru default di akhir. Rapor `DRAFT` mengikuti master; rapor `FINAL` menyimpan snapshot urutan.
4. **Nilai 0–100, maksimal 2 desimal.** `final_score` dihitung server:
   - K13: rata-rata pengetahuan dan keterampilan (atau salah satu yang terisi).
   - Merdeka: `final_score` yang dikirim; fallback rata-rata komponen bila ada.
5. **Predikat dihitung server dari KKM mapel:** A ≥ KKM + 10, B ≥ KKM, C ≥ KKM − 10, D < KKM − 10. Jika KKM belum diisi, server memakai fallback A ≥ 90, B ≥ 80, C ≥ 70, D < 70. Aturan dan fallback ditampilkan di endpoint profil.
6. **Mapel yang diharapkan** diturunkan dari `schedule_events` bertipe KBM pada tahun ajaran dan rombel tersebut, termasuk rombel gabungan. Admin tetap dapat menambah mapel aktif lain secara manual. Finalisasi tidak memaksa semua mapel jadwal terisi (jadwal bisa belum lengkap), tetapi UI menampilkan peringatan.
7. **Kehadiran manual** pada MVP karena tidak ada rentang tanggal semester. Bantuan “hitung dari absensi” ditunda sampai ada `report_periods` dengan `start_date`/`end_date`.
8. **Sekolah satu kurikulum utama**, tetapi mode penilaian disimpan per rapor agar histori aman. Default dari `REPORT_GRADING_MODE`.
9. **PDF adalah dokumen resmi.** Data sekolah (nama, alamat, kota, NPSN, logo) diambil dari fitur **Konfigurasi Sekolah**; fallback ke aset/default bila belum diisi. Kepala sekolah diambil dari riwayat berdasarkan `report_date` dan disimpan sebagai snapshot di rapor. Lihat `docs/rencana-konfigurasi-sekolah.md`.
10. **Pengaturan E-Rapor per tahun ajaran.** Ukuran kertas, margin, dan mode rapor disimpan di `erapor_settings` (satu baris per tahun ajaran) dan diatur lewat sub-menu **Pengaturan E-Rapor**. Menerapkan pengaturan mengubah seluruh rapor `DRAFT` pada tahun itu; rapor `FINAL` tidak diubah dan memakai snapshot kertas/margin saat finalisasi. Mode dikunci per tahun (bukan per kartu). Setiap perubahan menghasilkan audit log, dan tahun ajaran baru mewarisi pengaturan tahun sebelumnya.
11. **Admin penuh, guru ter-scope.** Admin memakai `require_admin` untuk seluruh endpoint. Input nilai guru memakai `GET /erapor/context` dan scope dari `teacher_subjects`, `rombels.homeroom_teacher_id`, dan `schedule_events` KBM. Rekap kehadiran, kepribadian, dan catatan wali kelas memakai `/erapor/homeroom/*`: guru non-admin hanya mendapat kelas dengan `rombels.homeroom_teacher_id` miliknya, tanpa bergantung pada penugasan mapel. Finalisasi, reopen, ekstrakurikuler, PDF batch, dan pengaturan kertas tetap Admin-only; PDF tunggal dapat diakses wali kelas untuk kelasnya.
11. **Batch PDF maksimum 500 rapor** untuk membatasi memori dan waktu proses.
12. **Tidak ada penghapusan data permanen** kecuali rapor `DRAFT`; siswa/mapel dinonaktifkan, bukan dihapus, sehingga FK `RESTRICT` aman untuk histori.

### 4.4 Struktur periode rapor

Satu tahun ajaran adalah wadah; dua semester adalah periode rapor yang independen.

```text
Tahun Ajaran 2026/2027
├── Semester GANJIL
│   └── report_cards (satu per siswa, semester='GANJIL')
└── Semester GENAP
    └── report_cards (satu per siswa, semester='GENAP')
```

Konsekuensi desain:

- `semester` wajib pada semua endpoint input, daftar, finalisasi, dan cetak.
- Query Ganjil tidak pernah mengembalikan data Genap, dan sebaliknya.
- Finalisasi Ganjil tidak mengunci Genap; masing-masing memiliki status sendiri.
- Tidak ada penyalinan nilai otomatis Ganjil → Genap pada MVP. Fitur “salin dari semester sebelumnya” dapat ditambahkan pada fase 2.
- Kedua semester selalu tersedia untuk setiap tahun ajaran; tidak perlu membuat master data periode baru. Bila sekolah membutuhkan pengaturan tanggal, buka/tutup input, atau penjadwalan finalisasi, tambahkan `report_periods` pada fase berikutnya.

### 4.5 Scope input nilai guru

Guru harus memiliki profil `Teacher` aktif. Scope diturunkan dari data yang sudah ada (tanpa tabel baru):

- **Wali kelas** dari `rombels.homeroom_teacher_id`: semua mapel yang tersedia di rombelnya.
- **Guru mapel** dari `teacher_subjects`: hanya mapel yang di-assign.
- **Kelas guru mapel** dari `schedule_events` bertipe KBM, termasuk `additional_rombels`: guru hanya mengisi kelas tempat ia dijadwalkan untuk mapel tersebut.
- **Fallback**: bila suatu mapel yang di-assign belum punya jadwal KBM sama sekali pada tahun ajaran itu, semua rombel tahun tersebut dibuka untuk mapel itu. Jika mapel sudah dijadwalkan (termasuk oleh guru lain), guru yang tidak punya pair jadwal tidak mendapat akses.
- **Peran gabungan**: gabungan otomatis, tanpa mode ganda. Di kelas wali, semua mapel tersedia; di kelas lain, hanya mapel yang diampu menurut aturan jadwal/fallback.
- **Rekap wali kelas**: kehadiran, kepribadian (pilihan Sangat Baik/Baik/Cukup/Kurang), dan catatan diisi melalui `/erapor/homeroom/*` hanya untuk kelas dengan `rombels.homeroom_teacher_id` milik guru tersebut. Admin tetap dapat mengakses semua kelas.
- **Review rapor**: wali kelas dan admin dapat membuka modal Review Rapor yang merender PDF tanpa mengunduh lebih dulu, lalu mengunduh dari modal. Wali kelas dibatasi ke rapor kelasnya; PDF batch tetap Admin.
- **Yang tetap Admin**: finalisasi, buka kembali, ekstrakurikuler, PDF batch, dan pengaturan kertas.

---

## 5. Rancangan data

### 5.1 Enum

- `Semester`: `GANJIL`, `GENAP`
- `ReportStatus`: `DRAFT`, `FINAL`
- `GradingMode`: `K13`, `MERDEKA`

### 5.2 DDL konseptual

> DDL di bawah adalah rancangan konseptual. Implementasi SQLAlchemy boleh memakai `Enum` atau `CHECK` constraint; yang penting nilai dan aturan validasinya sama.

```sql
CREATE TABLE report_cards (
    id UUID PRIMARY KEY,
    academic_year_id UUID NOT NULL REFERENCES academic_years(id) ON DELETE RESTRICT,
    semester VARCHAR(10) NOT NULL CHECK (semester IN ('GANJIL','GENAP')),
    student_id UUID NOT NULL REFERENCES students(id) ON DELETE RESTRICT,
    rombel_id UUID NOT NULL REFERENCES rombels(id) ON DELETE RESTRICT,
    student_name VARCHAR(100) NOT NULL,
    nisn VARCHAR(20),
    rombel_name VARCHAR(50) NOT NULL,
    homeroom_teacher_name VARCHAR(100),
    headmaster_name VARCHAR(100),
    grading_mode VARCHAR(20) NOT NULL DEFAULT 'K13'
        CHECK (grading_mode IN ('K13','MERDEKA')),
    report_date DATE,
    status VARCHAR(10) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT','FINAL')),
    homeroom_notes TEXT,
    sick_days INTEGER NOT NULL DEFAULT 0 CHECK (sick_days >= 0),
    permission_days INTEGER NOT NULL DEFAULT 0 CHECK (permission_days >= 0),
    absent_days INTEGER NOT NULL DEFAULT 0 CHECK (absent_days >= 0),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, academic_year_id, semester)
);

CREATE INDEX ix_report_cards_year_sem_rombel
    ON report_cards (academic_year_id, semester, rombel_id);
CREATE INDEX ix_report_cards_status ON report_cards (status);

CREATE TABLE report_card_subjects (
    id UUID PRIMARY KEY,
    report_card_id UUID NOT NULL REFERENCES report_cards(id) ON DELETE CASCADE,
    subject_id UUID NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    subject_name VARCHAR(100) NOT NULL,
    knowledge_score NUMERIC(5,2)
        CHECK (knowledge_score BETWEEN 0 AND 100),
    skills_score NUMERIC(5,2)
        CHECK (skills_score BETWEEN 0 AND 100),
    final_score NUMERIC(5,2)
        CHECK (final_score BETWEEN 0 AND 100),
    predicate VARCHAR(2) CHECK (predicate IN ('A','B','C','D')),
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (report_card_id, subject_id)
);

CREATE INDEX ix_report_card_subjects_subject
    ON report_card_subjects (subject_id);
```

`UNIQUE (student_id, academic_year_id, semester)` memastikan satu rapor per siswa per semester. Karena semester hanya Ganjil/Genap, seorang siswa maksimal memiliki dua rapor per tahun ajaran.

Catatan implementasi:

- Model ditambahkan ke `apps/backend/app/models.py`; schema Pydantic ke `apps/backend/app/schemas.py`.
- Migrasi baru `0013_erapor.py` (revisi `0012_school_profile`), termasuk pembuatan enum/constraint dan `downgrade` yang bersih. Bila E-Rapor dikerjakan sebelum Konfigurasi Sekolah, gunakan `0012_erapor` dan sesuaikan revisinya saat implementasi.
- `headmaster_name` diisi saat finalisasi dari kepala sekolah yang aktif pada `report_date` (`school_headmasters`); PDF memakai snapshot tersebut.
- `ReportCard` memakai relasi ke `Student`, `Rombel`, `AcademicYear`, dan `ReportCardSubject`; `ReportCardSubject` memakai relasi ke `Subject`.
- `updated_at` diisi eksplisit di service saat menyimpan (UTC).
- `report_date` diisi otomatis saat finalisasi memakai `local_today()` dari `apps/backend/app/services/attendance_records.py` (Asia/Makassar). Rapor DRAFT tidak memiliki tanggal final.
- `average_score` tidak disimpan; dihitung dari `final_score` saat membaca daftar/detail rapor.

### 5.3 Aturan turunan nilai

```text
KKM efektif = kkm dari payload, lalu default_kkm mapel, lalu kosong.

K13:
  final_score = rata-rata(knowledge_score, skills_score) yang terisi
  predikat    = berbasis KKM efektif

MERDEKA:
  final_score = final_score dari payload; jika kosong, fallback rata-rata komponen
  predikat    = berbasis KKM efektif

KKM:
  final_score = final_score dari payload; jika kosong, fallback rata-rata komponen
  predikat    = berbasis KKM efektif

Predikat berbasis KKM:
  A jika final >= KKM + 10
  B jika final >= KKM
  C jika final >= KKM - 10
  D jika final < KKM - 10

Fallback jika KKM kosong:
  A jika final >= 90; B jika >= 80; C jika >= 70; D jika < 70
```

- Nilai kosong diperbolehkan pada `DRAFT`, tetapi finalisasi menolak baris mapel tanpa `final_score`.
- Baris mapel dengan seluruh nilai dan deskripsi kosong dihapus saat simpan massal.
- Deskripsi maksimum 1.000 karakter; catatan wali kelas maksimum 2.000 karakter.
- `sick_days`, `permission_days`, `absent_days` adalah bilangan bulat 0–365.

### 5.4 Migrasi dan integrasi

- Migrasi `0013_erapor` membuat dua tabel, enum/constraint, index, dan kolom `headmaster_name`.
- `headmaster_name` diisi saat finalisasi dari riwayat kepala sekolah pada `report_date` (fitur Konfigurasi Sekolah); rapor `FINAL` tidak berubah bila riwayat diedit.
- `delete_academic_year` di `apps/backend/app/api/school.py` ditambah pemeriksaan `ReportCard` → 409 “Tahun ajaran masih digunakan oleh rapor”.
- `delete_rombel` ditambah pemeriksaan `ReportCard` → 409 “Rombel masih digunakan oleh rapor”.
- `delete_subject` dan `delete_student` sudah berupa deaktivasi, sehingga aman.
- Perubahan `students.rombel_id` tidak mengubah rapor `FINAL`; rapor `DRAFT` memakai snapshot yang diperbarui saat disimpan.
- FK `RESTRICT` pada `academic_years`, `students`, `rombels`, dan `subjects` melindungi histori; endpoint hapus harus menangani pelanggaran FK dengan 409, bukan 500.

### 5.5 Berkas yang akan disentuh saat implementasi

Backend:

- `apps/backend/app/models.py` — enum dan model `ReportCard`, `ReportCardSubject`.
- `apps/backend/app/schemas.py` — schema input/output, validator nilai dan duplikat.
- `apps/backend/app/api/erapor.py` — router baru `/api/v1/erapor`.
- `apps/backend/app/api/__init__.py` — registrasi router.
- `apps/backend/app/api/school.py` — pemeriksaan rapor pada hapus tahun ajaran/rombel.
- `apps/backend/app/services/report_cards.py` — hitung nilai/predikat, snapshot kepala sekolah, dan generator PDF.
- `apps/backend/app/services/erapor_access.py` — scope wali kelas/guru mapel dari `teacher_subjects`, `rombels.homeroom_teacher_id`, dan jadwal KBM.
- `apps/backend/app/services/school_profile.py` — sumber identitas sekolah dan resolusi kepala sekolah (fitur Konfigurasi Sekolah).
- `apps/backend/app/core/config.py` — mode penilaian, batas batch, dan fallback identitas.
- `apps/backend/alembic/versions/0013_erapor.py` — migrasi tabel/enum/constraint + `headmaster_name`.
- `apps/backend/tests/test_erapor_*.py` — pengujian backend.
- `apps/backend/.env.example` — contoh konfigurasi rapor.

Frontend:

- `apps/frontend/src/pages/erapor.tsx` — halaman Input Nilai.
- `apps/frontend/src/pages/erapor/rapor.tsx` — halaman daftar/editor rapor.
- `apps/frontend/src/components/erapor/` — komponen tabel, filter, editor, preview.
- `apps/frontend/src/types/erapor.ts` dan `apps/frontend/src/types/index.ts` — tipe dan ekspor.
- `apps/frontend/src/hooks/useSchoolProfile.ts` — identitas sekolah untuk preview/pratinjau (fitur Konfigurasi Sekolah).
- `apps/frontend/src/components/AdminLayout.tsx` — grup navigasi E-Rapor.
- `apps/frontend/src/styles/erapor.css` dan `src/styles/globals.css` — gaya halaman.
- `apps/frontend/e2e/erapor.spec.ts`, `pages.spec.ts`, `auth.spec.ts` — pengujian E2E.

---

## 6. Rancangan API

Prefix: `/api/v1/erapor`. Semua endpoint `Depends(require_admin)`.

### 6.1 Daftar endpoint

| Method | Path | Fungsi | Aturan penting |
|---|---|---|---|
| GET | `/profile` | Profil sekolah dari Konfigurasi Sekolah, mode penilaian default, ambang predikat, batas batch | Tidak memuat rahasia; dipakai untuk preview frontend. |
| GET | `/subjects?academic_year_id=&rombel_id=` | Daftar mapel untuk input rapor | Menggabungkan mapel dari jadwal KBM, mapel yang sudah punya nilai, dan mapel aktif; flag `in_schedule`, `has_grades`. |
| GET | `/overview?academic_year_id=&semester=&rombel_id=` | Ringkasan progres | Jumlah siswa, rapor, draft, final, mapel terisi, terakhir diperbarui. |
| GET | `/grades?academic_year_id=&semester=&rombel_id=&subject_id=` | Matriks nilai satu mapel | Semua siswa aktif di rombel, termasuk yang belum punya rapor. |
| PUT | `/grades` | Simpan massal satu mapel | Atomik; buat rapor yang belum ada; kosongkan baris yang seluruh nilainya null; tolak bila ada rapor `FINAL`. |
| GET | `/cards?academic_year_id=&semester=&rombel_id=&status=&q=&page=&limit=` | Daftar rapor | Paginasi; filter status dan pencarian nama/NISN. |
| GET | `/cards/{student_id}?academic_year_id=&semester=` | Detail rapor | 404 bila belum ada; menyertakan mapel, snapshot, dan nilai. |
| PUT | `/cards/{student_id}?academic_year_id=&semester=` | Buat/perbarui rapor + ganti seluruh baris mapel | Wajib `rombel_id` saat membuat; tolak 409 bila `FINAL`; validasi duplikat mapel. |
| DELETE | `/cards/{student_id}?academic_year_id=&semester=` | Hapus rapor draft | 409 bila `FINAL`; 204 bila berhasil. |
| POST | `/cards/{student_id}/finalize?academic_year_id=&semester=` | Finalisasi | Minimal satu mapel, semua baris punya `final_score`; idempoten. |
| POST | `/cards/finalize-bulk` | Finalisasi massal per rombel | Body `academic_year_id`, `semester`, `rombel_id`; finalisasi semua rapor DRAFT yang lengkap, lewati yang belum lengkap beserta alasannya, hitung yang sudah FINAL; idempoten. |
| POST | `/cards/{student_id}/reopen?academic_year_id=&semester=` | Buka kembali | Hanya Admin; idempoten. |
| GET | `/cards/{student_id}/pdf?academic_year_id=&semester=` | PDF satuan | Draft diberi watermark; `Cache-Control: private, no-store`. |
| POST | `/batch-pdf` | PDF satu rombel | Body `academic_year_id`, `semester`, `rombel_id`, opsional `student_ids`; maksimum 500; 422 bila tidak ada rapor. |

Semua endpoint yang memakai `semester` wajib menyertakannya secara eksplisit. Data Semester Ganjil dan Genap tidak pernah dicampur; finalisasi dan PDF juga dipisahkan per semester.

Fase 2 (belum di MVP): `GET /export?format=xlsx` dan `POST /import` untuk template Excel.

### 6.2 Contoh payload simpan massal

```json
{
  "academic_year_id": "uuid",
  "semester": "GANJIL",
  "rombel_id": "uuid",
  "subject_id": "uuid",
  "entries": [
    {
      "student_id": "uuid",
      "knowledge_score": 85,
      "skills_score": 80,
      "description": "Menguasai materi dengan baik."
    }
  ]
}
```

Perilaku server:

- Validasi tahun ajaran, rombel, mapel, dan relasi rombel–tahun ajaran.
- Validasi semua siswa aktif dan berada di rombel tersebut; duplikat `student_id` ditolak.
- Untuk K13: `final_score` = rata-rata komponen yang terisi; `predicate` dihitung.
- Untuk Merdeka: `final_score` dari payload; fallback rata-rata komponen bila perlu.
- Bila satu entri gagal validasi, seluruh request 422 dengan `errors: [{student_id, field, message}]`; tidak ada penulisan.
- Bila ada rapor `FINAL` di antara siswa, 409 dengan daftar nama; tidak ada penulisan.
- Respons memuat `saved_count`, `cleared_count`, `cards_created`, dan nilai hasil hitung server.

### 6.3 Contoh payload editor rapor

```json
{
  "rombel_id": "uuid",
  "homeroom_notes": "Tingkatkan kedisiplinan dan partisipasi di semester berikutnya.",
  "sick_days": 1,
  "permission_days": 2,
  "absent_days": 0,
  "subjects": [
    {
      "subject_id": "uuid",
      "knowledge_score": 85,
      "skills_score": 80,
      "description": "Menguasai materi dengan baik."
    }
  ]
}
```

- `subjects` menggantikan seluruh baris mapel rapor (full replace) dalam satu transaksi.
- `subject_id` duplikat ditolak 422.
- `grading_mode` ditentukan saat rapor dibuat dari `REPORT_GRADING_MODE` dan tidak berubah otomatis; dapat diubah selama `DRAFT` bila diperlukan.
- `rombel_id` wajib saat membuat rapor; saat memperbarui hanya boleh berubah selama `DRAFT`.

### 6.4 Aturan error

- 403: bukan Admin.
- 404: tahun ajaran/rombel/siswa/mapel/rapor tidak ada.
- 409: rapor final, duplikat rapor, tahun ajaran/rombel masih dipakai.
- 422: nilai di luar 0–100, siswa bukan anggota rombel, mapel duplikat, payload tidak lengkap, batch melebihi 500.

### 6.5 Alur data

1. Frontend memuat `/profile`, daftar tahun ajaran, rombel, dan mapel.
2. Admin memilih tahun ajaran dan **semester (Ganjil/Genap)**; pilihan ini menentukan seluruh data yang dimuat.
3. Admin memilih rombel dan mapel.
4. `GET /grades` mengembalikan roster siswa dan nilai yang sudah ada untuk semester tersebut.
5. Admin mengisi grid; `PUT /grades` menyimpan massal dan mengembalikan nilai hasil hitung server.
6. Admin membuka `GET /cards/{student_id}` untuk koreksi per mapel, catatan, dan kehadiran.
7. `PUT /cards/{student_id}` menyimpan header dan seluruh baris mapel.
8. `POST /finalize` (satuan) atau `POST /cards/finalize-bulk` (per rombel) mengunci rapor semester tersebut; `GET /pdf` atau `POST /batch-pdf` mencetak.
9. Rapor final hanya dapat diubah setelah `POST /reopen`.

---

## 7. Rancangan UI/UX

### 7.1 Halaman

**`/erapor` — Input Nilai**

- Selector utama: tahun ajaran, **semester (Ganjil/Genap)**, rombel, mapel (inline, karena ini kontrol utama halaman, bukan filter daftar).
- Admin melihat semua tahun/rombel/mapel. Guru hanya melihat hasil `GET /erapor/context`: rombel wali kelas dan/atau kelas mapel yang dijadwalkan, dengan fallback bila mapel belum dijadwalkan.
- Badge peran: `Admin`, `Wali Kelas`, `Guru Mapel`, atau `Wali Kelas + Guru Mapel`, disertai nama kelas wali dan mapel yang diampu.
- Semester ditampilkan sebagai badge di header dan pada setiap rapor; mengganti semester memuat data yang berbeda.
- Ringkasan progres: total siswa, terisi, draft, final.
- Tabel: No, Nama, NISN, Pengetahuan, Keterampilan, Nilai Akhir (read-only), Predikat (read-only), Deskripsi, Status. Kolom “Aksi”/tautan rapor hanya untuk Admin.
- Tombol Simpan. Tautan “Buka rapor siswa” hanya untuk Admin.
- Mobile: tabel dapat digeser horizontal, kolom nama sticky, input minimal 44 px; status “belum disimpan” terlihat.

**`/erapor/rapor` — Rapor Siswa**

- Filter dalam `ModalDialog` (tahun ajaran, semester, rombel, status, pencarian) sesuai konvensi repo.
- Daftar dan detail selalu terikat pada tahun ajaran + semester yang dipilih; tidak ada tampilan campuran Ganjil/Genap.
- Daftar rapor dengan status, rata-rata, jumlah mapel, dan tombol “Buka”.
- Detail rapor melalui query `?student_id=...`: identitas siswa, tabel mapel (tambah/hapus/edit), nilai, deskripsi, kehadiran, catatan wali kelas, tanggal rapor, finalisasi/reopen, unduh PDF.
- Preview HTML menyerupai A4; PDF tetap menjadi dokumen final.
- Tidak ada tombol salin Ganjil → Genap pada MVP; fitur tersebut dicatat sebagai kandidat fase 2.

**Navigasi**

- Grup **E-Rapor** di `apps/frontend/src/components/AdminLayout.tsx` berisi “Input Nilai” dan “Rapor Siswa” untuk Admin.
- Nav Guru memuat grup **E-Rapor → Input Nilai** (`/erapor`); “Rapor Siswa” tetap Admin-only.
- Halaman `/erapor` memakai `GET /erapor/context` untuk kedua peran; `adminOnly` tidak dipakai pada halaman ini agar guru dapat masuk.

### 7.2 Komponen dan berkas

- `apps/frontend/src/pages/erapor.tsx`
- `apps/frontend/src/pages/erapor/rapor.tsx`
- `apps/frontend/src/components/erapor/` (grade table, filter modal, report card editor, preview, `PaperSettingsModal`)
- `apps/frontend/src/types/erapor.ts`
- `apps/frontend/src/styles/erapor.css`, diimpor dari `apps/frontend/src/styles/globals.css`
- `apps/frontend/src/components/AdminLayout.tsx` (tambah grup nav)
- `apps/frontend/e2e/erapor.spec.ts`, `apps/frontend/e2e/paper-settings.spec.ts`, pembaruan `pages.spec.ts` dan `auth.spec.ts`

### 7.3 UX dan aksesibilitas

- Label eksplisit, `aria-invalid`, ringkasan error di atas tabel, fokus ke input bermasalah.
- Konfirmasi sebelum finalisasi; tombol reopen diberi peringatan.
- Cegah kehilangan data: indikator perubahan dan `beforeunload` saat ada input belum disimpan.
- Target sentuh 44 px, tidak ada overflow horizontal halaman pada viewport 390 px.
- Nilai akhir/predikat dihitung server; frontend hanya menampilkan hasil server agar tidak ada dua sumber kebenaran.
- Gunakan `ModalDialog` untuk filter daftar, bukan kontrol inline di toolbar.
- Gunakan `AdminLayout adminOnly` agar guru dialihkan ke `/attendance`.

---

## 8. Cetak PDF

- Ukuran kertas, margin, dan mode rapor mengikuti **Pengaturan E-Rapor per tahun ajaran** di sub-menu E-Rapor: A4 (210 × 297 mm), F4 (215 × 330 mm), atau Custom Size, dengan margin Normal (15 mm), Moderate (12,5 mm), atau Narrow (10 mm). Default A4 + Normal; tidak ada lagi fallback otomatis A4 → F4. Jika isi rapor panjang, admin memilih F4 agar tetap satu halaman. Mengubah pengaturan tahun ajaran menimpa mode semua rapor DRAFT pada tahun itu; rapor FINAL tidak diubah.
- Batas Custom Size: lebar 200–330 mm, tinggi 200–500 mm, dan area cetak minimal 180 mm agar tabel rapor tidak melewati kertas.
- Satu rapor per halaman; batch memakai page break. Rapor yang lebih panjang dari satu halaman akan berlanjut ke halaman berikutnya sesuai pengaturan kertas.
- Header: logo sekolah dari Konfigurasi Sekolah (fallback `apps/backend/app/assets/logo.png`), nama sekolah, alamat/NPSN, judul “LAPORAN HASIL BELAJAR”.
- Identitas: nama siswa, NISN, kelas, tahun ajaran, semester.
- Tabel nilai:
  - K13: No, Mata Pelajaran, Pengetahuan, Keterampilan, Nilai Akhir, Predikat, Deskripsi.
  - Merdeka: No, Mata Pelajaran, Nilai Akhir, Predikat, Deskripsi.
  - KKM: No, Mata Pelajaran, KKM, Nilai Angka, Nilai Huruf, Predikat, Deskripsi.
  - Header dirender sebagai `Paragraph` agar dapat wrap; lebar K13 8/38/22/22/18/14/58 mm dan padding horizontal 4 pt. Header diulang saat tabel terpotong halaman.
- Bagian kehadiran: Sakit, Izin, Alpa.
- Catatan wali kelas.
- Tanda tangan: tempat/tanggal, wali kelas, kepala sekolah, orang tua/wali. Wali kelas dari snapshot; kepala sekolah dari `report_cards.headmaster_name` (snapshot saat finalisasi) atau kepala sekolah aktif bila snapshot kosong; ruang tanda tangan tetap kosong.
- Watermark “DRAFT” bila status belum final.
- Nama file disanitasi, misalnya `rapor-{nisn}-{tahun}-{semester}.pdf` dan `rapor-{rombel}-{tahun}-{semester}.pdf`.
- Sumber identitas: fitur **Konfigurasi Sekolah** untuk nama, alamat, kota, NPSN, dan logo; fallback ke `apps/backend/app/assets/logo.png` dan nama default bila belum diisi.
- Konfigurasi environment yang tersisa:
  - `REPORT_GRADING_MODE` (`K13`/`MERDEKA`)
  - `REPORT_BATCH_LIMIT` (default 500)
- Generator di `apps/backend/app/services/report_cards.py`, memakai `reportlab.platypus` agar deskripsi panjang dapat wrap; pola streaming mengikuti `apps/backend/app/api/reports.py`.
- PDF dibuat di memori, tidak disimpan ke disk publik, dan memakai `Cache-Control: private, no-store`.

---

## 9. Tingkat kesulitan dan estimasi

Skala: 1 = trivial, 2 = rendah, 3 = sedang, 4 = tinggi, 5 = sangat tinggi.

| Area | Kesulitan | Estimasi | Alasan |
|---|---:|---:|---|
| Analisis & keputusan format rapor | 2 | 1–2 hari | Perlu input sekolah (K13/Merdeka, layout, predikat). |
| Skema, model, migrasi | 3 | 2–3 hari | Dua tabel, enum, constraint, snapshot, integrasi FK. |
| API baca (profil, mapel, overview, matriks, detail) | 3 | 3–4 hari | Join jadwal/siswa/rombel, snapshot, validasi konteks. |
| API tulis (batch upsert, ganti mapel, finalisasi) | 4 | 4–5 hari | Atomik, lock status, validasi per baris, hitung nilai. |
| UI input nilai massal | 4 | 5–6 hari | Grid 30+ siswa, mobile, validasi, unsaved changes. |
| UI daftar & editor rapor | 3 | 3–4 hari | Tambah/hapus mapel, preview, status, PDF. |
| PDF satuan & batch | 4 | 3–4 hari | Layout resmi, wrapping, page break, watermark. |
| Test, E2E, dokumentasi | 3 | 3–4 hari | pytest, Playwright, cetak manual. |

Estimasi per area di atas saling tumpang tindih (backend, frontend, dan PDF dapat dikerjakan paralel setelah API stabil). **Total MVP dengan paralelisasi: 20–27 person-days.**

> Estimasi ini **tidak termasuk** fitur Konfigurasi Sekolah (16–22 person-days, lihat `docs/rencana-konfigurasi-sekolah.md`). Bila keduanya dirilis bersama, integrasi branding/PDF dapat dihitung sekali.

Perbandingan cakupan:

| Cakupan | Kesulitan | Estimasi |
|---|---:|---:|
| Hanya daftar nilai tanpa finalisasi/PDF | 2,5/5 | 8–12 hari |
| **MVP yang direkomendasikan** | **4/5** | **20–27 hari** |
| + impor Excel + riwayat penempatan + portal siswa/orang tua | 5/5 | 35+ hari |

Faktor yang menaikkan kesulitan:

- Format rapor resmi belum tersedia/contohnya belum pasti.
- Impor Excel dengan validasi dan laporan error per baris.
- Riwayat rombel/tahun ajaran lampau.
- Kebutuhan portal siswa/orang tua dan tanda tangan digital.
- Rekap kehadiran otomatis yang benar secara bisnis.

Tingkat kesulitan operasional untuk sekolah:

- Penyiapan master data: rendah (sudah ada).
- Input nilai per semester: **sedang–tinggi** (misalnya 30 siswa × 10 mapel = 300 nilai + deskripsi); grid massal membantu, impor Excel sangat direkomendasikan pada fase 2.
- Dua siklus input per tahun (Ganjil dan Genap): beban data dua kali lipat, tetapi alurnya sama.
- Finalisasi dan distribusi cetak: rendah–sedang.
- Tata kelola koreksi nilai: perlu kebijakan siapa yang boleh reopen.

---

## 10. Roadmap

| Fase | Pekerjaan | Estimasi | Dependensi |
|---|---|---:|---|
| 0 | Konfirmasi format rapor, ambang predikat, data sekolah, dan contoh cetak | 1–2 hari | — |
| 1 | Model, enum, migrasi, schema, config, endpoint baca dasar | 4–5 hari | Fase 0 |
| 2 | API simpan massal, editor rapor, finalisasi/reopen, validasi | 4–5 hari | Fase 1 |
| 3 | UI Input Nilai dan Rapor Siswa, navigasi, tipe, CSS | 7–9 hari | Fase 1–2 |
| 4 | Generator PDF satuan/batch, preview, cetak manual | 3–4 hari | Fase 1–2 (dapat paralel dengan fase 3) |
| 5 | pytest, Playwright E2E, dokumentasi aktual, verifikasi build | 3–4 hari | Fase 2–4 |
| 6 (opsional) | Ekspor/impor Excel, rekap kehadiran otomatis, riwayat rombel | 8–12 hari | Fase 5 |

Urutan: fase 2 bergantung pada 1; fase 3 dan 4 dapat berjalan paralel setelah API stabil; fase 5 menutup semuanya. **Konfigurasi Sekolah** (fitur terpisah, 16–22 hari) sebaiknya selesai sebelum fase 4 (PDF) agar nama/logo/kepala sekolah tersedia; bila belum, gunakan fallback aset/default dan integrasikan ulang sebelum rilis. Setelah implementasi, perbarui:

- `docs/architecture_and_database_schema.md`
- `docs/fastapi_endpoints_specification.md`
- `README.md`
- `apps/backend/.env.example` dan `.env.example` (konfigurasi rapor)

---

## 11. Risiko dan mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Format K13 vs Kurikulum Merdeka belum pasti | Tinggi; skema/PDF bisa berubah | Putuskan di Fase 0; simpan `grading_mode` per rapor; dukung dua mode. |
| Layout rapor resmi belum ada contoh | Tinggi; PDF perlu revisi | Minta contoh rapor sekolah; buat template terpisah yang mudah diubah. |
| Siswa sudah pindah rombel saat input tahun lalu | Sedang–tinggi; roster kosong | Snapshot rombel; untuk MVP batasi input tahun berjalan; riwayat penempatan di fase 2. |
| Mapel tidak lengkap di jadwal | Sedang; rapor kurang mapel | Turunkan dari jadwal + tombol tambah mapel manual; peringatan saat finalisasi. |
| Volume input nilai besar | Sedang–tinggi; admin kewalahan | Grid massal; impor Excel fase 2; tombol salin nilai. |
| Rekap kehadiran otomatis tidak akurat | Sedang; angka rapor salah | Input manual pada MVP; otomatisasi menunggu rentang semester. |
| Rapor final tidak sengaja berubah | Sedang; dokumen resmi berubah | Status `FINAL` mengunci; reopen khusus Admin; `updated_by`. |
| PDF batch besar lambat/habis memori | Sedang | Batas 500, generate streaming, benchmark 30/100 rapor. |
| Konkurensi dua admin | Rendah–sedang; duplikat | Unique constraint + transaksi atomik + 409. |
| FK menghalangi hapus master data | Rendah; 500 error | Pemeriksaan eksplisit di endpoint hapus tahun ajaran/rombel → 409. |
| Data pribadi siswa bocor | Tinggi | Admin-only, PDF tidak disimpan publik, `no-store`, audit `updated_by`. |

---

## 12. Rencana pengujian

### 12.1 Backend

Berkas baru: `apps/backend/tests/test_erapor_grades.py`, `test_erapor_cards.py`, `test_erapor_pdf.py` (atau satu berkas terpisah sesuai kebutuhan).

- Fixture tahun ajaran, rombel, siswa, mapel, dan jadwal KBM.
- `GET /subjects` memuat mapel jadwal dan mapel yang sudah dinilai.
- `PUT /grades` membuat rapor + baris mapel, menghitung final/predikat, idempoten, dan mengosongkan nilai.
- Nilai 101, -1, duplikat siswa, siswa di luar rombel, rombel beda tahun ajaran → 422 tanpa penulisan.
- Rapor `FINAL` tidak dapat diubah/dihapus; `reopen` mengizinkan edit.
- `PUT /cards/{student_id}` mengganti mapel, menolak mapel duplikat, dan memperbarui snapshot saat draft.
- Finalisasi gagal bila tidak ada mapel atau ada nilai kosong; berhasil bila lengkap.
- Finalisasi massal per rombel memfinalisasi rapor lengkap, melewati dan melaporkan rapor yang belum lengkap, tetap menghitung rapor FINAL, dan hanya dapat dipanggil Admin.
- `GET /cards/{student_id}/pdf` mengembalikan `%PDF-` dan non-kosong; batch limit dan 404/422.
- Guru mendapat 403 pada semua endpoint; Admin berhasil.
- Hapus tahun ajaran/rombel yang dipakai rapor → 409.
- Migrasi `alembic upgrade head` dan `downgrade`.

### 12.2 Frontend/Playwright

Berkas baru: `apps/frontend/e2e/erapor.spec.ts`; pembaruan `pages.spec.ts` dan `auth.spec.ts`.

- Admin membuka menu E-Rapor, memilih tahun/semester/rombel/mapel, mengisi nilai, menyimpan, reload, dan melihat nilai yang sama.
- Validasi nilai > 100 menampilkan pesan dan tidak menyimpan.
- Finalisasi mengunci form; reopen mengaktifkan kembali.
- Admin memfinalisasi seluruh rapor satu rombel dari halaman Rapor Siswa; hasilnya menampilkan jumlah berhasil, sudah final, dan siswa yang belum lengkap.
- Unduh PDF satuan dan batch; verifikasi nama file dan header `%PDF-`.
- Filter daftar rapor dalam `ModalDialog`; pencarian siswa.
- Guru tidak melihat menu E-Rapor dan dialihkan saat membuka `/erapor` langsung.
- Viewport 390 px: navigasi, target sentuh 44 px, dan tidak ada overflow halaman.
- Jalankan test terarah, lalu seluruh suite `npm run e2e`; jangan klaim lulus bila infrastruktur gagal.

### 12.3 Manual

- Cetak PDF A4, periksa page break, deskripsi panjang, tanda tangan, dan watermark draft.
- Uji 30+ siswa dalam satu batch.
- Periksa karakter Indonesia dan tampilan di Chrome/Edge serta Chrome Android.
- Verifikasi PDF final tidak berubah setelah data siswa diubah (snapshot).

---

## 13. Kriteria penerimaan

- [ ] Admin dapat menyimpan nilai satu mapel untuk seluruh siswa dalam satu rombel; data bertahan setelah reload.
- [ ] Satu siswa hanya punya satu rapor per tahun ajaran/semester; duplikat ditolak.
- [ ] Data Semester Ganjil dan Genap terpisah: mengubah atau memfinalisasi Ganjil tidak memengaruhi Genap, dan masing-masing dapat dicetak sendiri.
- [ ] Nilai akhir dan predikat dihitung server serta konsisten di UI dan PDF.
- [ ] Rapor `FINAL` terkunci; hanya Admin dapat reopen; `updated_by` tercatat.
- [ ] Rapor memuat minimal satu mapel; finalisasi menolak nilai kosong.
- [ ] PDF satuan dan batch berhasil diunduh, A4, memuat identitas, nilai, kehadiran, catatan, dan tanda tangan.
- [ ] PDF memakai identitas/logo dari Konfigurasi Sekolah dan kepala sekolah yang aktif pada `report_date`; snapshot rapor lama tidak berubah saat riwayat kepala sekolah diedit.
- [ ] Guru mendapat 403 dan tidak melihat menu E-Rapor.
- [ ] Tahun ajaran/rombel yang dipakai rapor tidak dapat dihapus (409).
- [ ] Backend test dan seluruh E2E frontend lulus; cetak manual diverifikasi.
- [ ] Dokumentasi arsitektur/API/README diperbarui sesuai implementasi.

---

## 14. Pertanyaan yang perlu dikonfirmasi

Pertanyaan ini tidak menghalangi penyusunan dokumen, tetapi harus dijawab sebelum Fase 1. Default yang direkomendasikan ada di kanan.

1. Kurikulum yang dipakai: **K13**, **Kurikulum Merdeka**, atau keduanya? → Default: K13, dengan dukungan mode Merdeka per rapor.
2. Format rapor resmi: kolom apa saja, ambang predikat, dan siapa yang menandatangani? → Default: tabel K13 di atas; A ≥ 90, B ≥ 80, C ≥ 70, D < 70; wali kelas + kepala sekolah + orang tua.
3. Ringkasan kehadiran: manual atau otomatis? → Default: manual pada MVP.
4. Apakah impor Excel dibutuhkan pada rilis pertama? → Default: fase 2; ekspor Excel menyusul.
5. Apakah perlu input nilai untuk tahun ajaran/semester lampau? → Default: fokus tahun berjalan; riwayat penempatan fase 2.
6. Tanggal rapor: per siswa atau satu tanggal untuk semua? → Default: per rapor, default hari ini (Asia/Makassar), dapat diubah.
7. Siapa yang boleh finalisasi/reopen? → Default: Admin saja.
8. Apakah perlu nilai ekstrakurikuler, P5, sikap, ranking, atau portal orang tua? → Default: di luar MVP.
9. Data sekolah (nama, alamat, NPSN, kepala sekolah, kota, logo) akan diambil dari fitur **Konfigurasi Sekolah** (`docs/rencana-konfigurasi-sekolah.md`); apakah fitur itu dikerjakan sebelum PDF E-Rapor? → Default: ya.
10. Apakah harus terintegrasi dengan e-Rapor Kemdikbud/Dapodik? → Default: tidak; fitur native di aplikasi ini.
11. Apakah perlu fitur salin nilai/deskripsi dari semester sebelumnya? → Default: tidak pada MVP; kandidat fase 2.
12. Apakah perlu halaman “Periode Rapor” untuk membuka/menutup semester atau mengatur tanggal? → Default: tidak; semester Ganjil/Genap selalu tersedia dan status diatur per rapor. Tambahkan `report_periods` bila diperlukan.

---

## 15. Fitur terkait: Konfigurasi Sekolah

Rencana terpisah: `docs/rencana-konfigurasi-sekolah.md`.

Ringkasan:

- Tabel `school_profiles` untuk nama, nama pendek, alamat, kota, NPSN, logo, visi, dan misi.
- Tabel `school_headmasters` untuk riwayat kepala sekolah dengan rentang tanggal.
- Halaman admin `/management/school-profile`, unggah logo, dan endpoint publik branding.
- E-Rapor memakai identitas sekolah dari konfigurasi dan menyimpan `headmaster_name` snapshot saat finalisasi.
- Urutan yang disarankan: Konfigurasi Sekolah (`0012_school_profile`) lalu E-Rapor (`0013_erapor`).

Dampak ke E-Rapor:

- Menggantikan environment `REPORT_SCHOOL_*`/`REPORT_CITY` dengan data konfigurasi.
- Menambah kolom `headmaster_name` pada `report_cards`.
- PDF memakai logo/nama/alamat/NPSN dari konfigurasi; kepala sekolah dari snapshot.
- E-Rapor `/profile` membaca profil sekolah dari konfigurasi.

---

## 16. Referensi repo

- Aturan arsitektur dan stack: `AGENTS.md`, `docs/ai_agent_rules_instructions.md`
- Rencana Konfigurasi Sekolah: `docs/rencana-konfigurasi-sekolah.md`
- Skema dan fitur yang sudah ada: `docs/architecture_and_database_schema.md`
- Spesifikasi endpoint aktual: `docs/fastapi_endpoints_specification.md`
- Pola ekspor PDF/XLSX: `apps/backend/app/api/reports.py`
- Generator PDF kartu: `apps/backend/app/services/student_cards.py`
- Model dan schema backend: `apps/backend/app/models.py`, `apps/backend/app/schemas.py`
- RBAC: `apps/backend/app/deps.py`
- Layout admin dan navigasi: `apps/frontend/src/components/AdminLayout.tsx`
- Panduan E2E: `docs/frontend-e2e-testing.md`
- Contoh dokumen perencanaan lain: `docs/rencana-fondasi-cbt.md`

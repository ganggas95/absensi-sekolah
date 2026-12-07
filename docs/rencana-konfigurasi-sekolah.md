# Rencana Feature Konfigurasi Sekolah

**Status: MVP IMPLEMENTED** — tabel, API, halaman admin, unggah logo, riwayat kepala sekolah, dan integrasi branding/PDF sudah tersedia dengan migrasi `0012_school_profile`, pengujian backend, dan E2E.

**Tanggal disusun:** 2 Desember 2026
**Cakupan:** aplikasi Absensi Siswa SMPI Bina Cendekia Aqwam (monorepo FastAPI + Next.js)

---

## 1. Ringkasan eksekutif

Saat ini identitas sekolah **hardcoded** di beberapa tempat: sidebar, halaman login, halaman kartu pelajar/kartu ujian, dan PDF kartu di backend. Tidak ada tabel konfigurasi sekolah, endpoint, maupun halaman pengaturan. Rencana E-Rapor akan memakai konfigurasi ini untuk identitas PDF, menggantikan environment variable nama/alamat/NPSN/kota sekolah.

Rekomendasi implementasi:

- Tabel singleton `school_profiles` untuk nama, nama pendek, alamat, kota, NPSN, logo, visi, dan misi.
- Tabel `school_headmasters` untuk riwayat kepala sekolah dengan rentang tanggal.
- Halaman admin `/management/school-profile` untuk mengubah profil, mengunggah logo, dan mengelola riwayat kepala sekolah.
- Endpoint publik terbatas untuk branding (nama, logo, alamat, NPSN, visi, misi, kepala sekolah aktif).
- Integrasi ke sidebar, login, halaman awal, kartu pelajar/kartu ujian, dan PDF E-Rapor.
- Snapshot `headmaster_name` pada rapor agar cetakan lama tetap memakai kepala sekolah pada tanggal rapor.

**Tingkat kesulitan: Sedang (3/5).** Estimasi **16–22 person-days** untuk satu full-stack developer (±3–4 minggu kalender termasuk review dan buffer). Kesulitan utama ada di unggah/validasi logo, aturan riwayat kepala sekolah, dan penggantian branding yang masih tersebar.

> **Kesimpulan:** fitur layak dibangun tanpa infrastruktur baru. Media penyimpanan logo dapat memakai volume `student_photos` yang sudah ada (`MEDIA_DIR`). Fitur ini sebaiknya dikerjakan **sebelum atau paralel** dengan E-Rapor, karena PDF E-Rapor membutuhkan identitas sekolah dan kepala sekolah.

---

## 2. Tujuan dan kriteria sukses

### Tujuan

1. Admin dapat mengubah identitas sekolah: nama, alamat, logo, NPSN, visi, dan misi.
2. Admin dapat mengelola riwayat kepala sekolah; sistem dapat menentukan kepala sekolah yang aktif pada tanggal tertentu.
3. Seluruh tampilan branding memakai konfigurasi sekolah dengan fallback yang aman.
4. PDF E-Rapor dan kartu memakai nama, logo, alamat, NPSN, dan kepala sekolah yang benar.
5. Data publik tidak membocorkan informasi sensitif; hanya Admin yang dapat mengubah konfigurasi.

### Kriteria sukses

- Admin dapat menyimpan nama, alamat, kota, NPSN, visi, dan misi; data bertahan setelah reload.
- Logo dapat diunggah, diganti, dan dihapus; format/tidak valid ditolak dengan pesan jelas.
- Riwayat kepala sekolah mendukung pergantian lintas tahun ajaran tanpa tumpang tindih.
- Menambah kepala sekolah aktif baru otomatis menutup periode kepala sekolah sebelumnya (opsional, default aktif).
- PDF E-Rapor memakai kepala sekolah yang aktif pada `report_date`; rapor lama memakai snapshot saat finalisasi.
- Sidebar, login, halaman awal, kartu pelajar, dan kartu ujian memakai nama/logo dari konfigurasi.
- Endpoint tulis hanya untuk Admin; endpoint publik hanya memuat field branding.
- Backend test, Playwright E2E, dan pemeriksaan cetak manual lulus.

---

## 3. Analisis kondisi saat ini

### 3.1 Branding yang masih hardcoded

| Berkas | Kondisi saat ini | Dampak |
|---|---|---|
| `apps/frontend/src/components/AdminLayout.tsx` | `/logo.png`, teks “SMPI” dan “Bina Cendekia Aqwam” | Sidebar tidak mengikuti konfigurasi. |
| `apps/frontend/src/pages/login.tsx` | Logo, nama, dan footer “Absensi Siswa SMPI · Bina Cendekia Aqwam” | Halaman login tidak dinamis. |
| `apps/frontend/src/pages/index.tsx` | Judul “Absensi Siswa SMPI” | Halaman awal tidak dinamis. |
| `apps/frontend/src/pages/cards.tsx` | Logo dan nama sekolah pada pratinjau kartu pelajar | Pratinjau tidak sesuai konfigurasi. |
| `apps/frontend/src/pages/exam-cards.tsx` | Logo dan nama sekolah pada pratinjau kartu ujian | Pratinjau tidak sesuai konfigurasi. |
| `apps/backend/app/services/student_cards.py` | `LOGO_PATH` dan teks “SMPI BINA CENDEKIA AQWAM” | PDF kartu tidak mengikuti konfigurasi. |
| `apps/backend/app/main.py` | Judul aplikasi “Absensi Siswa SMPI” | Opsional; tidak memengaruhi PDF. |
| `apps/frontend/e2e/auth.spec.ts` | Ekspektasi heading “Absensi Siswa SMPI” | Perlu disesuaikan bila judul menjadi dinamis. |

### 3.2 Aset yang dapat dipakai

- `MEDIA_DIR` dan volume `student_photos` sudah persisten; logo dapat disimpan di `MEDIA_DIR/school`.
- Pipeline validasi gambar siswa di `apps/backend/app/api/students.py` dapat dijadikan acuan untuk validasi logo.
- `apps/backend/app/photo_storage.py` menunjukkan pola URL dan path file; dapat dibuat modul serupa untuk logo.
- `AdminLayout`, `ModalDialog`, `Toast`, dan pola form master data sudah tersedia.
- `require_admin` dan `current_user` tersedia untuk RBAC.
- PDF memakai `reportlab`; logo raster dapat langsung dipakai `ImageReader`.

### 3.3 Kesenjangan

- Tidak ada tabel profil sekolah atau riwayat kepala sekolah.
- Tidak ada endpoint konfigurasi sekolah.
- Tidak ada unggah logo sekolah.
- Tidak ada halaman pengaturan sekolah.
- Branding tersebar di banyak berkas frontend/backend.
- E-Rapor sebelumnya direncanakan memakai environment variable; rencana terbaru memakai konfigurasi sekolah.
- Tidak ada mekanisme snapshot kepala sekolah pada dokumen historis.

---

## 4. Ruang lingkup

### 4.1 MVP

- Profil sekolah singleton: nama, nama pendek (opsional), alamat, kota (opsional), NPSN, visi, misi.
- Logo sekolah: unggah, ganti, hapus, pratinjau, fallback ke logo bawaan.
- Riwayat kepala sekolah: nama, NIP (opsional), tanggal mulai, tanggal selesai; satu kepala sekolah aktif.
- Halaman admin `/management/school-profile`.
- Endpoint publik untuk branding dan profil ringkas.
- Integrasi ke sidebar, login, halaman awal, pratinjau kartu pelajar/kartu ujian, PDF kartu, dan PDF E-Rapor.
- Snapshot `headmaster_name` pada rapor E-Rapor.

### 4.2 Di luar cakupan MVP

- Multi-sekolah / satu instalasi untuk banyak sekolah.
- Riwayat versi lengkap untuk nama/alamat/logo/NPSN/visi/misi (hanya kepala sekolah yang historis).
- Unggah logo SVG (MVP hanya raster: PNG/JPEG/WebP).
- Media sosial, kontak, atau akreditasi sekolah.
- Halaman publik khusus profil sekolah (modal di login sudah cukup; halaman terpisah opsional).
- Tanda tangan digital kepala sekolah.
- Sinkronisasi otomatis dengan Dapodik.

---

## 5. Keputusan desain dan asumsi

1. **Single-tenant.** Satu instalasi melayani satu sekolah; `school_profiles` hanya boleh memiliki satu baris (`id = 1`). Multi-sekolah dapat ditambahkan nanti dengan `school_id` dan perubahan skema.
2. **Logo disimpan di media volume.** File berada di `MEDIA_DIR/school/{uuid}.png`, disajikan melalui URL publik berversi. `logo_url` null berarti memakai logo bawaan `app/assets/logo.png` (backend) dan `/logo.png` (frontend).
3. **Logo hanya raster.** Format yang diterima PNG/JPEG/WebP; SVG tidak diterima pada MVP untuk menghindari risiko script injection. Logo divalidasi, di-resize, dan di-encode ulang.
4. **Riwayat kepala sekolah memakai rentang tanggal.** `start_date` wajib; `end_date` null berarti masih aktif. Tidak boleh ada periode yang tumpang tindih dan maksimal satu periode aktif.
5. **Kepala sekolah historis ditentukan oleh tanggal.** `headmaster_for_date(date)` memilih periode yang mencakup tanggal tersebut. E-Rapor menyimpan snapshot `headmaster_name` saat finalisasi agar dokumen lama tidak berubah.
6. **Visi dan misi berupa teks bebas.** Misi dapat berisi beberapa baris; UI memakai `white-space: pre-line`.
7. **Kota ditambahkan untuk kebutuhan tanda tangan rapor** (“Makassar, 20 Desember 2026”). Field ini opsional dan tidak diminta secara eksplisit, tetapi diperlukan PDF.
8. **Nama pendek opsional** untuk sidebar. Bila kosong, diturunkan dari kata pertama nama sekolah.
9. **Endpoint publik terbatas.** Hanya nama, nama pendek, alamat, kota, NPSN, logo, visi, misi, dan nama kepala sekolah aktif. Tidak ada data akun, audit, atau riwayat lengkap.
10. **Semua perubahan hanya oleh Admin.** View publik tidak memerlukan autentikasi; mutasi memakai `require_admin`.
11. **Fallback aman.** Bila profil belum diisi atau API gagal, frontend memakai branding lama; PDF memakai logo aset dan nama default.
12. **Seed saat migrasi.** Baris profil default dibuat dengan nama sekolah saat ini; riwayat kepala sekolah dibiarkan kosong agar Admin mengisi data yang benar.
13. **Snapshot kepala sekolah ada di E-Rapor, bukan di tabel konfigurasi.** Tabel `school_headmasters` menyimpan riwayat; `report_cards.headmaster_name` menyimpan hasil snapshot per rapor.
14. **Media backup.** Logo ikut dalam volume `student_photos`; prosedur backup/restore yang ada harus mencakup direktori `school`.

---

## 6. Rancangan data

### 6.1 Sekolah (singleton)

```sql
CREATE TABLE school_profiles (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    name VARCHAR(150) NOT NULL,
    short_name VARCHAR(50),
    address TEXT,
    city VARCHAR(100),
    npsn VARCHAR(20),
    vision TEXT,
    mission TEXT,
    logo_url VARCHAR(255),
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- `id = 1` memastikan hanya satu baris.
- `logo_url` menyimpan path API, misalnya `/api/v1/school-profile/logo/{uuid}`.
- `name` wajib; field lain opsional.
- `npsn` divalidasi 8 digit bila diisi (dapat dilonggarkan sebelum implementasi).
- `vision` maksimum 2.000 karakter; `mission` maksimum 5.000 karakter.
- `address` maksimum 500 karakter; `city` maksimum 100 karakter.
- `short_name` maksimum 50 karakter; bila null, frontend menurunkan dari kata pertama `name`.

### 6.2 Riwayat kepala sekolah

```sql
CREATE TABLE school_headmasters (
    id UUID PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    nip VARCHAR(30),
    start_date DATE NOT NULL,
    end_date DATE,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (end_date IS NULL OR end_date >= start_date)
);

CREATE INDEX ix_school_headmasters_start_date
    ON school_headmasters (start_date);

-- Maksimal satu kepala sekolah aktif (end_date NULL).
CREATE UNIQUE INDEX uq_school_headmasters_current
    ON school_headmasters ((true)) WHERE end_date IS NULL;
```

- Overlap dicegah di service: sebelum insert/update, cek periode lain yang beririsan.
- Constraint eksklusi PostgreSQL (`EXCLUDE USING gist` dengan `daterange`) dapat ditambahkan sebagai pengaman tambahan, tetapi membutuhkan `btree_gist`; untuk MVP validasi service + test sudah cukup.
- `nip` opsional; berguna untuk dokumen resmi.
- Menambah kepala sekolah aktif baru:
  - Jika `close_current=true` (default) dan ada periode aktif lain dengan `start_date` lebih awal, set `end_date` periode lama menjadi `start_date - 1 hari` dalam transaksi yang sama.
  - Jika `start_date` baru sama dengan atau lebih awal dari `start_date` periode aktif, tolak 422; Admin harus menyesuaikan tanggal atau menutup periode lama secara manual.
  - Jika `close_current=false` dan sudah ada periode aktif, tolak 409/422 dengan pesan agar periode lama ditutup terlebih dahulu.
- Menghapus riwayat diperbolehkan dengan konfirmasi; rapor yang sudah final tetap memakai snapshot `headmaster_name`.

### 6.3 Resolusi kepala sekolah

```text
headmaster_for_date(date):
  SELECT * FROM school_headmasters
  WHERE start_date <= date
    AND (end_date IS NULL OR end_date >= date)
  ORDER BY start_date DESC
  LIMIT 1
```

- Bila tidak ada yang cocok → `None`.
- E-Rapor menyimpan `headmaster_name` hasil resolusi saat finalisasi.
- Jika `report_date` rapor kosong, gunakan `local_today()` (Asia/Makassar) saat finalisasi.
- PDF E-Rapor memakai snapshot; bila snapshot null, memakai kepala sekolah aktif hari ini (bila ada), lalu `"-"`.
- Admin melihat peringatan di UI bila tanggal rapor tidak memiliki kepala sekolah.

### 6.4 Penyimpanan logo

- Direktori: `get_settings().media_dir.resolve() / "school"`.
- Nama file: `{uuid}.png`; selalu PNG setelah re-encode.
- Validasi:
  - Ukuran maksimum 2 MB.
  - Format input JPEG/PNG/WebP.
  - Dimensi minimum 64×64, maksimum 4.000×4.000 piksel.
  - Lindungi dari decompression bomb (mengikuti pola foto siswa).
  - `ImageOps.exif_transpose`, resize maksimum 1.024×1.024.
  - Jika memiliki alpha, pertahankan di PNG; untuk PDF, komposit ke latar putih bila diperlukan.
- URL publik: `/api/v1/school-profile/logo/{logo_id}`.
- Saat logo diganti: tulis file baru → update DB → hapus file lama setelah commit. Jika commit gagal, hapus file baru.
- Saat logo dihapus: set `logo_url = NULL`, hapus file, frontend/PDF memakai fallback.
- Endpoint logo memakai `Cache-Control: public, max-age=31536000, immutable` karena URL mengandung UUID versi file.

### 6.5 Migrasi, seed, dan integrasi

- Migrasi `0012_school_profile.py` (revisi `0011_sface_128`) membuat dua tabel dan seed:
  ```sql
  INSERT INTO school_profiles (id, name, short_name)
  VALUES (1, 'SMPI Bina Cendekia Aqwam', 'SMPI')
  ON CONFLICT (id) DO NOTHING;
  ```
- Bila E-Rapor dikerjakan setelah fitur ini, migrasi E-Rapor menjadi `0013_erapor.py` (revisi `0012_school_profile`).
- Bila E-Rapor dikerjakan lebih dulu, gunakan `0012_erapor` dan `0013_school_profile`; PDF E-Rapor sementara memakai fallback sampai konfigurasi tersedia. Rekomendasi: **Konfigurasi Sekolah lebih dulu**.
- E-Rapor: tambah kolom `headmaster_name VARCHAR(100)` pada `report_cards`; isi saat finalisasi dari `headmaster_for_date(report_date)`.
- Kartu pelajar/ujian: `apps/backend/app/services/student_cards.py` menerima parameter branding (`school_name`, `logo_path`) dari API; fallback ke konstanta lama.
- Frontend: hook `useSchoolProfile` memakai endpoint publik; fallback ke branding lama bila gagal.
- Tidak ada perubahan pada volume Docker; `MEDIA_DIR` sudah persisten.

---

## 7. Rancangan API

Prefix: `/api/v1/school-profile`.

### 7.1 Endpoint admin

| Method | Path | Fungsi | Aturan penting |
|---|---|---|---|
| GET | `/` | Profil lengkap + riwayat kepala sekolah | Admin only. |
| PUT | `/` | Ubah nama, nama pendek, alamat, kota, NPSN, visi, misi | Validasi panjang/format; `logo_url` tidak diubah di sini. |
| POST | `/logo` | Unggah/ganti logo (multipart `logo`) | Admin only; validasi format/ukuran/dimensi; re-encode PNG. |
| DELETE | `/logo` | Hapus logo, kembali ke fallback | Admin only; 204. |
| GET | `/headmasters` | Daftar riwayat kepala sekolah | Admin only; urut tanggal mulai terbaru. |
| POST | `/headmasters` | Tambah riwayat | Validasi overlap; opsi `close_current` default true. |
| PUT | `/headmasters/{id}` | Ubah riwayat | Validasi overlap; hanya satu periode aktif. |
| DELETE | `/headmasters/{id}` | Hapus riwayat | Konfirmasi di UI; snapshot rapor tidak terpengaruh. |

### 7.2 Endpoint publik

| Method | Path | Fungsi | Aturan penting |
|---|---|---|---|
| GET | `/public` | Profil branding publik | Tanpa auth; hanya field non-sensitif. |
| GET | `/logo/{logo_id}` | Menyajikan file logo | Tanpa auth; 404 bila tidak ada; cache immutable. |

Contoh respons `/public`:

```json
{
  "name": "SMPI Bina Cendekia Aqwam",
  "short_name": "SMPI",
  "address": "Jl. Contoh No. 1",
  "city": "Makassar",
  "npsn": "12345678",
  "logo_url": "/api/v1/school-profile/logo/uuid",
  "vision": "Menjadi sekolah unggul...",
  "mission": "1. ...\n2. ...",
  "current_headmaster": {
    "name": "Nama Kepala Sekolah",
    "nip": "NIP",
    "start_date": "2025-07-01"
  }
}
```

### 7.3 Contoh payload

`PUT /api/v1/school-profile`:

```json
{
  "name": "SMPI Bina Cendekia Aqwam",
  "short_name": "SMPI",
  "address": "Jl. Pendidikan No. 1",
  "city": "Makassar",
  "npsn": "12345678",
  "vision": "Menjadi sekolah unggul yang berakhlak mulia.",
  "mission": "1. Menyelenggarakan pembelajaran bermutu.\n2. Membentuk karakter siswa."
}
```

`POST /api/v1/school-profile/headmasters`:

```json
{
  "name": "Nama Kepala Sekolah",
  "nip": "19800101 200501 1 001",
  "start_date": "2025-07-01",
  "end_date": null,
  "close_current": true
}
```

### 7.4 Aturan error

- 403: bukan Admin.
- 404: logo atau riwayat tidak ditemukan.
- 409: sudah ada kepala sekolah aktif saat `close_current=false`; konflik data.
- 413: logo terlalu besar.
- 415: format logo tidak didukung.
- 422: nama kosong, NPSN tidak valid, tanggal selesai sebelum mulai, periode tumpang tindih, dimensi logo tidak valid.

### 7.5 RBAC dan privasi

- Semua endpoint admin memakai `Depends(require_admin)`.
- `/public` dan `/logo/{id}` boleh diakses tanpa token untuk branding halaman login.
- `/public` tidak memuat `created_by`, `updated_by`, daftar riwayat, atau data akun.
- Logo disajikan sebagai file statis melalui API; tidak ada path filesystem yang diekspos.
- `Cache-Control`:
  - `/public`: `public, max-age=60` (agar perubahan nama/visi cepat terlihat).
  - `/logo/{id}`: `public, max-age=31536000, immutable` (URL berversi).
  - Endpoint admin: `no-store`.

---

## 8. Rancangan UI/UX

### 8.1 Halaman admin

Rute: `/management/school-profile`. Navigasi: tambahkan **“Konfigurasi Sekolah”** di grup **Master Data** pada `AdminLayout` (ikon `Settings` atau `School`).

Bagian halaman:

1. **Identitas Sekolah**
   - Nama sekolah (wajib), nama pendek, NPSN, alamat, kota.
   - Validasi inline; simpan dengan tombol “Simpan Profil”.
2. **Logo Sekolah**
   - Pratinjau logo saat ini / fallback.
   - Tombol unggah, ganti, hapus.
   - Keterangan format: PNG/JPEG/WebP, maks. 2 MB, disarankan persegi.
   - Setelah unggah, pratinjau dan sidebar/login ikut berubah.
3. **Visi & Misi**
   - Textarea visi dan misi; misi mendukung baris baru.
   - Pratinjau singkat.
4. **Kepala Sekolah**
   - Kartu kepala sekolah aktif.
   - Tabel riwayat: nama, NIP, periode, status.
   - Tombol “Tambah Kepala Sekolah”; modal berisi nama, NIP, tanggal mulai, tanggal selesai (opsional), dan opsi “Jadikan aktif”.
   - Bila menambahkan kepala sekolah aktif baru, tampilkan info bahwa periode lama akan ditutup sehari sebelum tanggal mulai.
   - Aksi edit/hapus dengan konfirmasi.
5. **Pratinjau Profil Publik**
   - Kartu ringkas yang menampilkan nama, logo, alamat, NPSN, visi/misi, dan kepala sekolah aktif.
   - Berguna untuk memastikan data yang akan tampil di login/PDF.

### 8.2 Tampilan publik

- Halaman login memakai nama dan logo dari `/school-profile/public`.
- Tambahkan tautan “Profil Sekolah” di login yang membuka `ModalDialog` berisi visi, misi, alamat, NPSN, dan kepala sekolah aktif.
- Halaman awal (`/`) memakai nama sekolah dari konfigurasi dengan fallback; judul utama tetap “Absensi Siswa” agar tidak rapuh terhadap perubahan nama.
- Sidebar `AdminLayout` memakai logo, nama pendek, dan nama sekolah.
- Pratinjau kartu pelajar/ujian memakai nama/logo dari konfigurasi.
- Bila API profil gagal, tampilkan branding fallback tanpa error yang mengganggu.

### 8.3 Komponen dan berkas

Frontend:

- `apps/frontend/src/pages/management/school-profile.tsx`
- `apps/frontend/src/components/school/SchoolProfileForm.tsx`
- `apps/frontend/src/components/school/SchoolLogoUploader.tsx`
- `apps/frontend/src/components/school/HeadmasterHistory.tsx`
- `apps/frontend/src/components/school/PublicSchoolProfileModal.tsx`
- `apps/frontend/src/hooks/useSchoolProfile.ts`
- `apps/frontend/src/types/school.ts` dan `src/types/index.ts`
- `apps/frontend/src/styles/school-profile.css`, diimpor dari `styles/globals.css`
- `apps/frontend/src/components/AdminLayout.tsx`
- `apps/frontend/src/pages/login.tsx`, `index.tsx`, `cards.tsx`, `exam-cards.tsx`
- `apps/frontend/e2e/school-profile.spec.ts`, pembaruan `pages.spec.ts` dan `auth.spec.ts`

Backend:

- `apps/backend/app/models.py` — `SchoolProfile`, `SchoolHeadmaster`.
- `apps/backend/app/schemas.py` — schema profil, logo, riwayat.
- `apps/backend/app/api/school_profile.py` — router baru.
- `apps/backend/app/api/__init__.py` — registrasi router.
- `apps/backend/app/services/school_profile.py` — profil, logo, resolusi/validasi kepala sekolah.
- `apps/backend/app/services/logo_storage.py` (atau `school_storage.py`) — simpan/validasi/hapus logo.
- `apps/backend/app/api/cards.py` — kirim branding ke generator PDF.
- `apps/backend/app/services/student_cards.py` — terima branding.
- `apps/backend/app/services/report_cards.py` — branding + snapshot kepala sekolah (E-Rapor).
- `apps/backend/alembic/versions/0012_school_profile.py` — tabel + seed.
- `apps/backend/tests/test_school_profile.py`, `test_school_headmasters.py`, `test_school_logo.py` — pengujian.

### 8.4 Aksesibilitas dan mobile-first

- Label form eksplisit; pesan error di dekat field dan ringkasan error di atas form.
- Target sentuh minimal 44 px.
- Bagian halaman ditumpuk vertikal pada viewport 390 px; tabel riwayat dapat digeser horizontal.
- Pratinjau logo memiliki `alt` yang menyebut nama sekolah.
- Modal kepala sekolah dapat digunakan dengan keyboard; fokus kembali ke tombol pemicu setelah ditutup.
- `beforeunload` atau indikator “belum disimpan” bila form profil berubah.

---

## 9. Integrasi branding

| Permukaan | Perubahan |
|---|---|
| Sidebar `AdminLayout` | Logo, nama pendek, dan nama sekolah dari `useSchoolProfile`; fallback lama. |
| Halaman login | Logo/nama/footer dari profil publik; tautan modal “Profil Sekolah” untuk visi/misi. |
| Halaman awal `/` | Nama sekolah dari profil publik; judul utama tetap “Absensi Siswa”. |
| Pratinjau kartu pelajar | Logo/nama sekolah dari profil publik. |
| Pratinjau kartu ujian | Logo/nama sekolah dari profil publik. |
| PDF kartu pelajar/ujian | `student_cards.py` menerima `school_name` dan `logo_path`; fallback aset. |
| PDF E-Rapor | Nama, alamat, kota, NPSN, logo dari profil; kepala sekolah dari snapshot rapor. |
| E-Rapor `/profile` | Mengembalikan info sekolah dari konfigurasi (selain mode penilaian/predikat). |
| Laporan absensi | Opsional: header sekolah pada PDF; tidak menghalangi MVP. |
| `main.py` | Opsional; judul aplikasi tetap statis. |

Catatan implementasi:

- Hook `useSchoolProfile` memakai `useQuery` dengan `queryKey: ["school-profile", "public"]`, `staleTime` 5 menit, dan fallback objek lokal.
- Setelah Admin menyimpan profil/logo, invalidasi `["school-profile"]` agar sidebar/login/pratinjau ikut berubah.
- `logo_url` null → `"/logo.png"`.
- Nama pendek null → kata pertama `name`.
- E-Rapor `headmaster_name` snapshot diisi saat finalisasi; PDF tidak boleh bergantung pada riwayat yang bisa berubah.
- Bila profil belum diisi dan PDF E-Rapor dicetak, gunakan nama default dan logo aset; tampilkan peringatan di UI E-Rapor.

---

## 10. Tingkat kesulitan dan estimasi

Skala: 1 = trivial, 2 = rendah, 3 = sedang, 4 = tinggi, 5 = sangat tinggi.

| Area | Kesulitan | Estimasi | Alasan |
|---|---:|---:|---|
| Skema, model, migrasi, seed | 2 | 1–2 hari | Dua tabel, singleton, index, seed. |
| API profil + RBAC + endpoint publik | 2 | 2–3 hari | CRUD sederhana, validasi field. |
| Unggah/validasi/penyajian logo | 3 | 2–3 hari | Pillow, keamanan file, replace/delete, cache. |
| Riwayat kepala sekolah + resolusi tanggal | 3 | 3–4 hari | Validasi overlap, auto-close, query historis. |
| Halaman admin + form + modal | 3 | 4–5 hari | Form, logo picker, tabel riwayat, mobile. |
| Integrasi branding frontend/PDF | 3 | 2–3 hari | Banyak titik hardcoded dan PDF. |
| Test, E2E, dokumentasi | 3 | 2–3 hari | Backend, Playwright, cetak manual. |

**Total MVP: 16–22 person-days; tingkat kesulitan 3/5 (Sedang).**

Perbandingan cakupan:

| Cakupan | Kesulitan | Estimasi |
|---|---:|---:|
| Hanya API profil tanpa logo/riwayat/UI | 2/5 | 6–9 hari |
| **MVP yang direkomendasikan** | **3/5** | **16–22 hari** |
| + halaman publik khusus + multi-sekolah + versioning penuh | 4/5 | 25+ hari |

Tingkat kesulitan operasional:

- Pengisian awal profil dan kepala sekolah: rendah.
- Unggah logo: rendah; perlu panduan ukuran/format.
- Perawatan riwayat kepala sekolah: rendah–sedang; perlu disiplin menutup periode saat pergantian.
- Dampak ke dokumen resmi: tinggi; kesalahan nama/kepala sekolah terlihat langsung di rapor.

---

## 11. Roadmap dan urutan dengan E-Rapor

| Fase | Pekerjaan | Estimasi | Dependensi |
|---|---|---:|---|
| A | Skema, model, migrasi, seed, API profil, endpoint publik | 3–4 hari | — |
| B | Logo storage, validasi, unggah/ganti/hapus, penyajian | 2–3 hari | A |
| C | Riwayat kepala sekolah, validasi overlap, resolusi tanggal | 3–4 hari | A |
| D | Halaman admin, form, logo picker, riwayat, pratinjau | 4–5 hari | B–C |
| E | Integrasi branding frontend/PDF + E-Rapor snapshot | 2–3 hari | D |
| F | Test backend, E2E, dokumentasi, cetak manual | 2–3 hari | E |

Rekomendasi urutan:

1. **Konfigurasi Sekolah lebih dulu** (`0012_school_profile`), lalu E-Rapor (`0013_erapor`).
2. Bila E-Rapor harus dimulai lebih dulu, PDF E-Rapor memakai fallback environment/aset sampai Konfigurasi Sekolah selesai; jadwalkan integrasi ulang sebelum rilis.
3. E-Rapor tahap input nilai tidak bergantung pada fitur ini; hanya tahap PDF dan tampilan identitas yang bergantung.
4. Setelah implementasi, perbarui `docs/architecture_and_database_schema.md`, `docs/fastapi_endpoints_specification.md`, `README.md`, dan `docs/rencana-e-rapor.md`.

---

## 12. Risiko dan mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Periode kepala sekolah tumpang tindih | Tinggi; dokumen resmi salah | Validasi service, test, dan opsi constraint eksklusi PostgreSQL. |
| Logo SVG berisi script | Tinggi; XSS | Tolak SVG pada MVP; hanya raster dan re-encode. |
| Logo terlalu besar/rusak | Sedang; PDF gagal | Batas ukuran/dimensi, decompression bomb protection, fallback aset. |
| Branding masih tersebar | Sedang; tampilan tidak konsisten | Inventaris tabel 3.1, hook terpusat, E2E untuk sidebar/login/kartu. |
| Cache logo lama | Rendah; logo tidak berubah | URL berversi UUID + cache immutable. |
| Data publik berlebihan | Sedang; privasi | Endpoint publik hanya field branding; tanpa akun/riwayat lengkap. |
| Profil kosong saat instalasi baru | Sedang; PDF tanpa nama | Seed default + fallback frontend/PDF. |
| Rapor historis berubah saat riwayat diedit | Tinggi; dokumen lama tidak konsisten | Snapshot `headmaster_name` saat finalisasi. |
| Backup tidak mencakup logo | Sedang; logo hilang | Dokumentasikan bahwa `MEDIA_DIR/school` ikut volume `student_photos`. |
| Multi-sekolah tidak didukung | Rendah; kebutuhan masa depan | Dokumentasikan single-tenant; tambahkan `school_id` bila perlu. |

---

## 13. Rencana pengujian

### 13.1 Backend

- Migrasi membuat tabel dan seed profil default (id=1).
- `GET /school-profile` (Admin) mengembalikan profil + riwayat; Guru 403.
- `PUT /school-profile` menyimpan field; validasi nama wajib, NPSN, panjang teks.
- `GET /school-profile/public` tanpa auth hanya memuat field publik.
- Unggah logo valid (PNG/JPEG/WebP) berhasil; file tersimpan; URL dapat diakses publik.
- Unggah logo invalid (PDF/SVG/terlalu besar/terlalu kecil) ditolak 415/413/422.
- Ganti logo menghapus file lama; hapus logo mengembalikan fallback.
- Riwayat kepala sekolah: tambah, edit, hapus; periode selesai sebelum mulai ditolak.
- Overlap periode ditolak; dua periode aktif ditolak.
- `close_current=true` menutup periode lama sehari sebelum tanggal mulai baru.
- `headmaster_for_date` mengembalikan nama yang benar untuk tanggal dalam/luar periode.
- E-Rapor finalisasi menyimpan `headmaster_name` sesuai `report_date`; PDF memakai snapshot.
- PDF kartu memakai nama/logo dari konfigurasi; fallback saat logo null.
- Migrasi `upgrade`/`downgrade`.

### 13.2 Frontend/Playwright

- Admin membuka `/management/school-profile`, mengubah nama/alamat/NPSN/visi/misi, menyimpan, reload, dan melihat data tersimpan.
- Unggah logo melalui input file; pratinjau berubah; logo tampil di sidebar/login.
- Hapus logo; fallback tampil.
- Tambah kepala sekolah aktif; periode lama otomatis tertutup; tabel riwayat benar.
- Tambah periode overlap; pesan error tampil dan data tidak tersimpan.
- Modal “Profil Sekolah” di login menampilkan visi/misi dan kepala sekolah aktif.
- Guru tidak melihat menu Konfigurasi Sekolah dan dialihkan saat membuka URL langsung.
- Viewport 390 px: form, tabel, dan modal tidak overflow; target sentuh 44 px.
- Pembaruan `pages.spec.ts` untuk rute baru dan `auth.spec.ts` untuk branding dinamis.

### 13.3 Manual

- Cetak PDF kartu dan E-Rapor; periksa logo, nama, alamat, NPSN, dan nama kepala sekolah.
- Buat rapor dengan tanggal di periode kepala sekolah lama; pastikan nama yang tercetak benar.
- Ganti logo; pastikan PDF baru memakai logo baru dan PDF lama tidak berubah.
- Backup/restore volume `student_photos`; pastikan logo ikut.
- Uji logo PNG transparan dan JPEG.

---

## 14. Kriteria penerimaan

- [ ] Admin dapat menyimpan nama, alamat, kota, NPSN, visi, dan misi.
- [ ] Logo dapat diunggah, diganti, dihapus, dan tampil di sidebar/login/kartu/PDF.
- [ ] Riwayat kepala sekolah mendukung periode tanggal tanpa tumpang tindih dan satu periode aktif.
- [ ] Menambah kepala sekolah aktif baru menutup periode lama secara otomatis (default).
- [ ] Endpoint publik hanya memuat field branding yang disetujui.
- [ ] E-Rapor memakai kepala sekolah yang benar berdasarkan tanggal rapor dan menyimpan snapshot.
- [ ] Branding fallback bekerja bila profil/logo belum diisi.
- [ ] Guru mendapat 403 pada endpoint tulis dan tidak melihat menu.
- [ ] Backend test dan seluruh E2E frontend lulus; cetak manual diverifikasi.
- [ ] Dokumentasi arsitektur/API/README diperbarui.

---

## 15. Pertanyaan yang perlu dikonfirmasi

1. Apakah field **kota** diperlukan untuk tanda tangan rapor? → Default: ya, opsional.
2. Apakah **nama pendek** diperlukan untuk sidebar? → Default: ya, opsional; fallback kata pertama nama.
3. Format logo yang wajib didukung: cukup PNG/JPEG/WebP, atau perlu SVG? → Default: raster saja.
4. Apakah visi/misi boleh tampil publik di halaman login? → Default: ya, melalui modal “Profil Sekolah”.
5. Apakah penambahan kepala sekolah aktif baru harus otomatis menutup periode lama? → Default: ya.
6. Apakah NIP kepala sekolah perlu disimpan? → Default: ya, opsional.
7. Apakah nama/alamat/logo juga perlu historis, atau hanya kepala sekolah? → Default: hanya kepala sekolah.
8. Apakah perlu halaman publik khusus `/profil-sekolah`? → Default: tidak; modal di login cukup.
9. Apakah semua branding hardcoded harus diganti pada rilis ini? → Default: ya, termasuk PDF kartu dan E-Rapor.
10. Apakah aplikasi akan multi-sekolah? → Default: tidak; single-tenant.

---

## 16. Referensi repo

- Rencana E-Rapor: `docs/rencana-e-rapor.md`
- Skema dan fitur yang sudah ada: `docs/architecture_and_database_schema.md`
- Spesifikasi endpoint aktual: `docs/fastapi_endpoints_specification.md`
- Pola validasi/penyimpanan foto: `apps/backend/app/api/students.py`, `apps/backend/app/photo_storage.py`
- Generator PDF kartu: `apps/backend/app/services/student_cards.py`
- RBAC: `apps/backend/app/deps.py`
- Layout admin dan navigasi: `apps/frontend/src/components/AdminLayout.tsx`
- Halaman login: `apps/frontend/src/pages/login.tsx`
- Panduan E2E: `docs/frontend-e2e-testing.md`
- Contoh dokumen perencanaan lain: `docs/rencana-fondasi-cbt.md`

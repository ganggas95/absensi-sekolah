# PRD — Input Nilai E-Rapor untuk Aplikasi Mobile Guru

> **Digantikan oleh:** [PRD E-Rapor Guru & Wali Kelas — Mobile](prd-erapor-guru-wali-kelas-mobile.md) v2.0. Dokumen ini dipertahankan sebagai riwayat versi 1.0.

| Field | Nilai |
| --- | --- |
| Nama dokumen | PRD Input Nilai E-Rapor — Mobile Guru |
| Versi | 1.0 (Draft) |
| Tanggal | 12 Desember 2026 |
| Status | Draft untuk review tim mobile |
| Pemilik | Tim Produk Absensi SMPI Bina Cendekia Aqwam |
| Platform | Android & iOS — React Native / Expo |
| Target rilis | Rilis aplikasi mobile berikutnya |
| Prasyarat backend | Endpoint e-Rapor scoped sudah tersedia; **tanpa migrasi baru** untuk fitur ini |
| Dokumen terkait | [Rencana E-Rapor](rencana-e-rapor.md), [Spesifikasi API](fastapi_endpoints_specification.md), [Arsitektur & Skema DB](architecture_and_database_schema.md), [PRD Sesi Absensi Mobile](prd-buka-tutup-sesi-absensi-mobile.md), [PRD Absensi Wajah Mobile](prd-absensi-wajah-mobile-guru.md) |

### Status implementasi per 12 Desember 2026

| Layer | Status |
| --- | --- |
| Scope guru (wali kelas, guru mapel, peran gabungan) | **Selesai** di backend |
| Endpoint `GET /erapor/context` | **Selesai** |
| Endpoint nilai scoped (`/subjects`, `/grades`, `/overview`) | **Selesai** |
| Halaman web Input Nilai untuk Guru | **Selesai** |
| Finalisasi, ekstrakurikuler, batch PDF | **Web Admin** — bukan fitur mobile |
| Catatan, kehadiran, kepribadian, dan review rapor wali kelas | **Web Rekap Wali Kelas** — tersedia untuk guru yang ditugaskan sebagai wali kelas; bukan fitur aplikasi mobile |
| Pengaturan kertas/PDF rapor | **Web Admin** — bukan fitur mobile |
| Aplikasi mobile Guru | **Belum** — ruang lingkup PRD ini |
| Migrasi database baru | **Tidak ada** |

> Backend harus sudah menjalankan seluruh migrasi repo sampai `0019_predicate_from_kkm`. Predikat dihitung dari KKM mapel (A ≥ KKM+10, B ≥ KKM, C ≥ KKM−10, D < KKM−10; fallback 90/80/70 bila KKM kosong).

---

## 1. Ringkasan Eksekutif

Admin sekolah saat ini masih menjadi bottleneck input nilai e-Rapor. Guru sudah dapat mengisi nilai melalui web, tetapi aplikasi mobile Guru baru mencakup absensi. PRD ini menambahkan **Input Nilai E-Rapor** ke aplikasi mobile Guru agar guru dapat mengisi nilai langsung dari HP, termasuk saat berada di kelas atau setelah mengajar.

Fitur ini mengikuti aturan akses yang sudah berjalan di backend:

1. **Wali kelas** dapat mengisi semua mata pelajaran di kelasnya.
2. **Guru mapel** dapat mengisi mata pelajaran yang diampu pada kelas yang dijadwalkan KBM untuknya.
3. Jika suatu mapel yang diampu belum dijadwalkan sama sekali pada tahun ajaran tersebut, semua kelas pada tahun itu dibuka untuk mapel tersebut.
4. Guru yang memiliki **kedua peran** otomatis mendapat gabungan izin tanpa harus memilih “mode”.

Mobile hanya menjadi klien. Server tetap menjadi sumber kebenaran untuk scope, validasi nilai, perhitungan nilai akhir/predikat, dan penolakan rapor final.

---

## 2. Latar Belakang & Masalah

### 2.1 Kondisi saat ini

- Aplikasi mobile Guru sudah memiliki login, daftar jadwal, sesi absensi, QR/NISN, absensi wajah, dan absensi guru.
- Input nilai e-Rapor masih dilakukan lewat web, baik oleh Admin maupun Guru.
- Guru sering tidak membawa laptop saat mengajar; menunda input nilai sampai kembali ke ruang guru menambah beban Admin.
- Input nilai adalah pekerjaan berulang per kelas dan per mapel; mobile dapat mempercepat pengisian tepat setelah kelas selesai.

### 2.2 Masalah pengguna

| Masalah | Dampak |
| --- | --- |
| Guru harus membuka laptop untuk mengisi nilai | Input tertunda, menumpuk di akhir semester |
| Admin mengerjakan input nilai untuk banyak guru | Beban Admin tinggi, rawan salah entri |
| Guru mapel tidak tahu kelas mana yang boleh dinilai | Risiko mengedit kelas/mapel yang bukan haknya |
| Wali kelas harus mengisi banyak mapel | Perlu perpindahan mapel yang cepat dan jelas |
| Rapor final tidak boleh diubah | Guru perlu umpan balik yang jelas, bukan error menyimpan yang membingungkan |

### 2.3 Peluang

- Backend sudah menyediakan scope yang tepat dan endpoint batch per mapel/kelas.
- Mobile dapat menampilkan daftar siswa, input nilai, validasi langsung, dan simpan per mapel.
- Guru dengan peran gabungan dapat memakai satu alur tanpa mode ganda.

---

## 3. Tujuan & Non-Tujuan

### 3.1 Tujuan

| ID | Tujuan | Ukuran keberhasilan |
| --- | --- | --- |
| G-01 | Guru dapat membuka Input Nilai dari aplikasi mobile | 100% guru pada pilot dapat menemukan menu e-Rapor |
| G-02 | Wali kelas dapat mengisi semua mapel di kelasnya | Tidak ada laporan “mapel tidak muncul” untuk kelas wali |
| G-03 | Guru mapel hanya melihat mapel/kelas yang boleh dinilai | 0 percobaan simpan lintas kelas yang berhasil |
| G-04 | Peran gabungan berjalan otomatis | Guru tidak perlu memilih mode Wali/Guru Mapel |
| G-05 | Penyimpanan jelas dan tidak menghilangkan input | Save error rate < 2% pada pilot; data draft tetap ada saat gagal |
| G-06 | Rapor final tidak dapat diedit | 100% percobaan edit rapor final ditolak dengan pesan jelas |
| G-07 | Admin tetap memegang finalisasi dan dokumen resmi | 0 aksi finalisasi/PDF dari mobile guru |

### 3.2 Non-tujuan (fase ini)

- Finalisasi atau membuka kembali rapor.
- Input catatan wali kelas.
- Input kehadiran (`sakit`, `izin`, `alpa`).
- Input ekstrakurikuler.
- Melihat/mengunduh PDF rapor.
- Pengaturan kertas dan margin cetak.
- Editor rapor lengkap seperti halaman web `/erapor/rapor`.
- Mode offline dengan antrean penyimpanan otomatis.
- Impor Excel.
- Portal siswa/orang tua.
- Multi-sekolah.
- Perubahan schema database atau migrasi baru.
- Perubahan perilaku web Admin.

---

## 4. Pengguna & Peran

| Persona | Kebutuhan utama | Hak akses |
| --- | --- | --- |
| **Wali kelas** | Mengisi semua mapel di kelasnya | Rombel dengan `homeroom_teacher_id` = user |
| **Guru mapel** | Mengisi mapel yang diampu di kelas yang diajar | Subject di `teacher_subjects` + kelas dari jadwal KBM |
| **Wali kelas + guru mapel** | Keduanya dalam satu alur | Gabungan otomatis |
| **Admin** | Finalisasi, catatan, kehadiran, ekstrakurikuler, PDF | Penuh, tetap di web; bukan target mobile |
| **Siswa** | Tidak berinteraksi | — |

Asumsi: akun mobile memakai role `GURU` dan memiliki profil `Teacher` aktif. Jika tidak ada profil aktif, context kosong dan layar menampilkan panduan menghubungi Admin.

---

## 5. Ruang Lingkup

### 5.1 In scope

1. Menu/entry **E-Rapor** pada navigasi Guru.
2. Layar `ERaporScopeScreen`:
   - memuat `GET /erapor/context`;
   - menampilkan badge peran (`Wali Kelas`, `Guru Mapel`, `Wali Kelas + Guru Mapel`);
   - memilih tahun ajaran, semester, rombel, dan mapel;
   - menampilkan ringkasan kelas wali/mapel yang diampu;
   - empty state bila tidak ada penugasan.
3. Layar `ERaporGradesScreen`:
   - memuat `GET /erapor/grades`;
   - input nilai sesuai mode `K13`, `MERDEKA`, atau `KKM`;
   - input deskripsi mapel;
   - indikator status `DRAFT`, `FINAL`, atau belum ada;
   - validasi client;
   - simpan melalui `PUT /erapor/grades`;
   - refresh setelah simpan.
4. State loading, error, offline, final, unsaved changes, dan konfirmasi.
5. Analytics, aksesibilitas, dan test plan.

### 5.2 Out of scope

- Semua item pada §3.2.
- Perubahan endpoint backend (kecuali bug kontrak yang ditemukan saat integrasi).
- Perubahan UI web.
- Fitur admin di mobile.

---

## 6. Definisi & Istilah

| Istilah | Definisi |
| --- | --- |
| **Context** | Hasil `GET /erapor/context`: role, flag peran, tahun ajaran, dan rombel yang boleh diakses. |
| **Rombel** | Kelompok belajar/kelas. |
| **Wali kelas** | Guru yang `rombels.homeroom_teacher_id`-nya menunjuk ke akun tersebut. |
| **Guru mapel** | Guru yang memiliki `teacher_subjects` untuk suatu mapel. |
| **Jadwal KBM** | `schedule_events` tipe `KBM`; menentukan kelas tempat guru mengajar suatu mapel. |
| **Fallback** | Jika mapel diampu belum punya jadwal KBM sama sekali pada tahun ajaran, semua rombel tahun itu dibuka untuk mapel tersebut. |
| **Grade matrix** | Daftar siswa aktif di satu rombel beserta nilai mapel terpilih. |
| **K13** | Mode nilai pengetahuan + keterampilan; nilai akhir dan predikat dihitung server. |
| **Merdeka** | Mode nilai akhir tunggal + deskripsi. |
| **KKM** | Mode KKM + nilai akhir + deskripsi; KKM diisi sekali per mapel/kelas. |
| **Draft** | Rapor `DRAFT`; masih dapat diubah guru. |
| **Final** | Rapor `FINAL`; read-only bagi guru. |
| **Dirty row** | Baris siswa yang nilainya berubah di perangkat dan belum disimpan. |
| **Cleared row** | Baris yang dikosongkan; backend menghapus baris mapel jika semua nilai/deskripsi kosong. |

---

## 7. Alur Pengguna

### 7.1 Alur utama

```mermaid
flowchart TD
    A[Guru login mobile] --> B[Menu E-Rapor]
    B --> C[GET /erapor/context]
    C -->|Kosong| D[Empty state: hubungi Admin]
    C -->|Ada scope| E[Tampilkan badge peran]
    E --> F[Pilih tahun ajaran + semester]
    F --> G[Pilih rombel dari context]
    G --> H[GET /erapor/subjects]
    H -->|Kosong| I[Empty state mapel]
    H --> J[Pilih mapel]
    J --> K[GET /erapor/grades + /overview]
    K --> L[Isi nilai + deskripsi]
    L --> M{Ada perubahan?}
    M -->|Tidak| K
    M -->|Ya| N[Simpan]
    N --> O[PUT /erapor/grades]
    O -->|200| P[Refresh matrix + toast sukses]
    O -->|409| Q[Refresh + banner rapor final]
    O -->|403/404| R[Refresh context + pesan]
    O -->|422/5xx| S[Pesan error, dirty state dipertahankan]
```

### 7.2 Alur wali kelas

1. Context menunjukkan `is_homeroom_teacher = true`.
2. Rombel wali tampil dengan label **“Wali Kelas”**.
3. Setelah rombel dipilih, `GET /erapor/subjects` mengembalikan semua mapel yang tersedia di kelas tersebut.
4. Guru memilih mapel dan mengisi nilai semua siswa.
5. Guru dapat berpindah mapel tanpa meninggalkan layar daftar siswa.

### 7.3 Alur guru mapel

1. Context hanya berisi kelas yang dijadwalkan untuk mapel yang diampu (atau semua kelas jika fallback).
2. Subject picker hanya menampilkan mapel yang boleh dinilai di rombel tersebut.
3. Guru tidak melihat kelas/mapel di luar scope.
4. Jika mencoba memanggil API di luar scope, server mengembalikan 403; mobile kembali ke pilihan yang valid.

### 7.4 Alur peran gabungan

1. Badge menampilkan **“Wali Kelas + Guru Mapel”**.
2. Rombel wali menampilkan label **“Wali Kelas”**.
3. Di kelas wali, semua mapel tersedia.
4. Di kelas lain, hanya mapel yang diampu/terjadwal.
5. Tidak ada toggle mode; konteks ditentukan oleh rombel dan mapel yang dipilih.

### 7.5 Alur menyimpan

1. Guru mengubah minimal satu nilai/deskripsi/KKM.
2. Tombol **Simpan Nilai** aktif; jumlah baris berubah dapat ditampilkan.
3. Tap simpan → tombol disabled + spinner.
4. Sukses → tampilkan toast, refetch matrix, reset dirty state.
5. Gagal → tombol aktif kembali, pesan error, input tetap.
6. Jika pengguna menekan back saat masih dirty → dialog konfirmasi.

---

## 8. Kebutuhan Fungsional

Prioritas: **M** = Must, **S** = Should, **C** = Could.

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-01 | M | Menu **E-Rapor** tersedia untuk role Guru. |
| FR-02 | M | Layar pertama memanggil `GET /erapor/context` dan menampilkan loading/error/empty. |
| FR-03 | M | Badge peran menampilkan Wali Kelas, Guru Mapel, atau gabungan. |
| FR-04 | M | Tahun ajaran diambil dari context; default tahun aktif. |
| FR-05 | M | Rombel hanya diambil dari `context.rombels`; jangan memakai endpoint admin. |
| FR-06 | M | Semester dapat dipilih Ganjil/Genap, default Ganjil. |
| FR-07 | M | Setelah rombel dipilih, panggil `GET /erapor/subjects` dan tampilkan mapel yang diizinkan. |
| FR-08 | M | Rombel wali diberi label dan semua mapel tersedia. |
| FR-09 | M | Setelah mapel dipilih, panggil `GET /erapor/grades` dan `GET /erapor/overview`. |
| FR-10 | M | Tampilkan daftar siswa aktif beserta nilai, predikat, deskripsi, dan status. |
| FR-11 | M | Mode K13: input Pengetahuan dan Keterampilan; Nilai Akhir/Predikat read-only dari server. |
| FR-12 | M | Mode Merdeka: input Nilai Akhir dan deskripsi; Predikat read-only. |
| FR-13 | M | Mode KKM: satu input KKM per mapel/kelas, input Nilai, dan deskripsi. |
| FR-14 | M | Nilai 0–100, maksimal 2 desimal; tampilkan error inline. |
| FR-15 | M | Deskripsi maksimal 1.000 karakter dengan counter saat mendekati batas. |
| FR-16 | M | Perubahan dilacak per siswa; tombol simpan hanya aktif jika ada dirty row. |
| FR-17 | M | Simpan mengirim hanya baris yang berubah; baris yang dikosongkan dikirim sebagai null agar terhapus. |
| FR-18 | M | Setelah sukses, refetch matrix/overview dan tampilkan `saved_count`/`cards_created` bila relevan. |
| FR-19 | M | Jika ada siswa dengan status `FINAL`, tampilkan banner read-only dan nonaktifkan simpan. |
| FR-20 | M | Jika tidak ada siswa, tampilkan empty state “Belum ada siswa aktif”. |
| FR-21 | M | Jika tidak ada mapel, tampilkan empty state dan sarankan hubungi Admin. |
| FR-22 | M | Jika pengguna meninggalkan layar dengan dirty row, tampilkan konfirmasi. |
| FR-23 | M | 401 → logout/login ulang sesuai alur auth existing. |
| FR-24 | M | 403 → pesan akses, refresh context, kembali ke pilihan valid. |
| FR-25 | M | 404 → pesan data tidak ditemukan dan refresh context. |
| FR-26 | M | 409 rapor final → refetch matrix dan mode read-only. |
| FR-27 | M | 422/5xx/network → pesan actionable, dirty state tidak hilang. |
| FR-28 | M | Mobile tidak menampilkan aksi finalisasi, PDF, catatan wali, kehadiran, atau ekstrakurikuler. |
| FR-29 | S | Tampilkan progress kelas dari `/overview` (siswa, rapor, draft, final). |
| FR-30 | S | Pull-to-refresh context/matrix. |
| FR-31 | S | Cache hasil per kombinasi tahun/semester/rombel/mapel. |
| FR-32 | S | Tampilkan indikator “di luar jadwal” bila mapel tersedia lewat fallback. |
| FR-33 | S | Haptic/toast ringan saat simpan sukses. |
| FR-34 | C | Shortcut dari daftar jadwal hari ini ke mapel yang diampu. |
| FR-35 | C | Mode gelap mengikuti tema aplikasi. |

---

## 9. UX / UI

### 9.1 Titik masuk

| Layar | Perubahan |
| --- | --- |
| Home/Dashboard Guru | Menu **E-Rapor** di dekat menu absensi. |
| `ScheduleListScreen`/`KbmScreen` | Opsional: shortcut “Input Nilai” untuk jadwal yang mapelnya diampu. |
| Menu profil/guru | Tidak perlu; gunakan menu utama. |

Tidak perlu menambahkan fitur e-Rapor ke layar absensi. Navigasi tetap sederhana.

### 9.2 `ERaporScopeScreen`

```
┌───────────────────────────────────┐
│ ←  E-Rapor                        │
│    [Wali Kelas + Guru Mapel]      │
├───────────────────────────────────┤
│  Wali kelas: Kelas 7B             │
│  Guru mapel: Matematika           │
├───────────────────────────────────┤
│  Tahun ajaran   [2098/2099    ▾]  │
│  Semester       [Ganjil       ▾]  │
│  Kelas          [Kelas 7B     ▾]  │
│  Mapel          [Matematika   ▾]  │
├───────────────────────────────────┤
│  32 siswa • 10 rapor • 0 final    │
│                                   │
│  [ Input Nilai ]                  │
└───────────────────────────────────┘
```

- Tahun ajaran dan semester disimpan di state sesi layar; default tahun aktif/Ganjil.
- Rombel yang `is_homeroom = true` diberi label **“Kelas 7B (Wali Kelas)”**.
- `subject.in_schedule = false` boleh ditampilkan sebagai **“di luar jadwal”** dengan warna netral; untuk guru, ini dapat terjadi karena fallback.
- Jika mapel hanya satu, tetap tampil sebagai selector agar konsisten.
- Tombol **Input Nilai** membuka `ERaporGradesScreen` dengan parameter yang dipilih.
- Jika context kosong atau mapel kosong, tampilkan empty state.

### 9.3 `ERaporGradesScreen`

#### Mode K13

```
┌───────────────────────────────────┐
│ ←  Matematika — Kelas 7B          │
│    Semester Ganjil                │
│    [DRAFT]  [Wali Kelas]          │
├───────────────────────────────────┤
│  Pengetahuan | Keterampilan       │
│  Nilai Akhir dan Predikat dihitung│
├───────────────────────────────────┤
│  Ani                              │
│  Pengetahuan [ 85 ]               │
│  Keterampilan [ 80 ]              │
│  Nilai akhir 82.5 • B  (server)   │
│  Deskripsi [...................]  │
├───────────────────────────────────┤
│  Budi                             │
│  ...                              │
├───────────────────────────────────┤
│  [ Simpan Nilai (2) ]  sticky     │
└───────────────────────────────────┘
```

#### Mode Merdeka

```
┌───────────────────────────────────┐
│ ←  IPA — Kelas 7C                 │
│    [DRAFT] [Guru Mapel]           │
├───────────────────────────────────┤
│  Ani                              │
│  Nilai Akhir [ 88 ]               │
│  Predikat B (server)              │
│  Deskripsi [...................]  │
├───────────────────────────────────┤
│  [ Simpan Nilai (1) ]             │
└───────────────────────────────────┘
```

#### Mode KKM

```
┌───────────────────────────────────┐
│ ←  Bahasa Arab — Kelas 7B         │
│    [DRAFT] [Wali Kelas]           │
├───────────────────────────────────┤
│  KKM mapel [ 70 ]                 │
├───────────────────────────────────┤
│  Ani                              │
│  Nilai [ 82 ]                     │
│  Deskripsi [...................]  │
├───────────────────────────────────┤
│  [ Simpan Nilai (1) ]             │
└───────────────────────────────────┘
```

- Gunakan `FlatList`/`SectionList` dengan virtualisasi.
- Tombol simpan sticky di atas safe area.
- Keyboard numerik untuk nilai; jangan memaksa fokus pindah otomatis.
- Deskripsi memakai text area/expandable; tampilkan counter `n/1000`.
- Nilai akhir/predikat hanya ditampilkan dari server, bukan dihitung di mobile.

### 9.4 State layar

| State | Tampilan |
| --- | --- |
| Memuat context | Skeleton/loading, menu lain tetap |
| Context kosong | Empty state “Belum ada kelas yang dapat dinilai” + panduan |
| Memuat mapel | Loading di selector/mapel |
| Tidak ada mapel | Empty state mapel |
| Memuat matrix | Skeleton daftar siswa |
| Tidak ada siswa | Empty state siswa |
| Matrix normal | Form input + tombol simpan |
| Ada final | Banner “Rapor sudah final” + form read-only |
| Ada dirty | Tombol simpan aktif + indikator “n perubahan” |
| Menyimpan | Tombol spinner, input disabled |
| Sukses | Toast + matrix/overview refresh |
| Gagal 403/404 | Pesan + refresh context |
| Gagal 409 | Banner final + matrix refetch |
| Gagal 422/5xx/offline | Banner error; dirty state dipertahankan |
| Offline | Banner “Tidak ada koneksi”; simpan disabled |

### 9.5 Copywriting

| Konteks | Teks |
| --- | --- |
| Menu | **E-Rapor** |
| Judul layar | **Input Nilai E-Rapor** |
| Badge wali | **Wali Kelas** |
| Badge mapel | **Guru Mapel** |
| Badge gabungan | **Wali Kelas + Guru Mapel** |
| Tombol | **Input Nilai** |
| Tombol simpan | **Simpan Nilai** / **Simpan Nilai (n)** |
| Sukses | “Nilai berhasil disimpan.” |
| Final | “Rapor sudah difinalisasi Admin. Hubungi Admin untuk membuka kembali.” |
| Kosong penugasan | “Belum ada kelas yang dapat dinilai. Pastikan penugasan wali kelas, mapel, dan jadwal sudah diatur.” |
| Tidak ada mapel | “Tidak ada mata pelajaran yang dapat dinilai di kelas ini.” |
| Tidak ada siswa | “Belum ada siswa aktif di kelas ini.” |
| Dirty leave title | **Batalkan perubahan?** |
| Dirty leave body | “Perubahan nilai yang belum disimpan akan hilang.” |
| Error umum | “Nilai gagal disimpan. Periksa koneksi lalu coba lagi.” |
| 403 kelas | “Anda tidak memiliki akses ke kelas ini.” |
| 403 mapel | “Anda tidak memiliki akses nilai untuk mapel ini di kelas tersebut.” |

### 9.6 Aksesibilitas & mobile

- Semua tombol ≥44×44 px.
- Label screen reader untuk setiap input: “Pengetahuan {nama}”, “Keterampilan {nama}”, “Nilai {nama}”, “Deskripsi {nama}”.
- Jangan hanya memakai warna untuk status; sertakan teks `DRAFT`/`FINAL`/“Belum ada”.
- Keyboard tidak menutupi input aktif; gunakan `KeyboardAvoidingView`/scroll yang sesuai.
- Dialog konfirmasi dirty menggunakan tombol **Tetap di Sini** dan **Buang Perubahan**.
- Back button Android mengikuti dialog dirty.
- Bahasa Indonesia; format angka desimal konsisten dengan web (titik pada input, tampilan boleh koma).

---

## 10. Aturan Bisnis & Otorisasi

| ID | Aturan |
| --- | --- |
| BR-01 | Mobile hanya untuk role `GURU` dengan profil `Teacher` aktif; Admin memakai web. |
| BR-02 | Wali kelas boleh menilai semua mapel di rombel `homeroom_teacher_id` miliknya. |
| BR-03 | Guru mapel hanya boleh menilai subject di `teacher_subjects`. |
| BR-04 | Kelas guru mapel ditentukan jadwal KBM miliknya, termasuk `additional_rombels`. |
| BR-05 | Jika mapel diampu tidak punya jadwal KBM sama sekali pada tahun ajaran, semua rombel tahun itu dibuka untuk mapel tersebut. |
| BR-06 | Jika mapel sudah dijadwalkan (termasuk oleh guru lain), guru tanpa pair jadwal tidak mendapat akses. |
| BR-07 | Peran gabungan = union scope; tidak ada mode terpisah. |
| BR-08 | Pada aplikasi mobile, finalisasi, reopen, catatan wali, kehadiran, ekstrakurikuler, PDF, dan pengaturan kertas tetap Admin/web. Web memiliki halaman Rekap Wali Kelas terpisah untuk guru yang menjadi wali kelas. |
| BR-09 | Nilai 0–100, maksimal 2 desimal; nilai akhir/predikat dihitung server. Predikat: A ≥ KKM+10, B ≥ KKM, C ≥ KKM−10, D < KKM−10; fallback 90/80/70 bila KKM kosong. |
| BR-10 | Mode KKM mengirim satu `kkm` per mapel/kelas; mobile tidak mengirim KKM per siswa. |
| BR-11 | Entries yang tidak dikirim tidak berubah; entries dengan nilai/deskripsi null menghapus baris mapel bila semuanya kosong. |
| BR-12 | `entries` minimal 1 dan maksimal 500; student harus aktif dan berada di rombel terpilih. |
| BR-13 | Rapor `FINAL` menolak simpan dengan 409; mobile harus refetch dan masuk mode read-only. |
| BR-14 | Scope selalu divalidasi server; mobile tidak boleh mengandalkan filter client sebagai keamanan. |
| BR-15 | Semester Ganjil/Genap independen; perpindahan semester harus memuat matrix baru. |
| BR-16 | Tidak ada penyimpanan offline ke server; saat offline hanya boleh membaca cache dan tidak mengaktifkan simpan. |
| BR-17 | Token tidak boleh ditulis ke log; data nilai/deskripsi tidak boleh masuk analytics. |
| BR-18 | Data guru hanya boleh diakses dengan bearer token dan HTTPS. |

---

## 11. Kontrak API

Base URL mobile: `<server>/api/v1`. Semua endpoint membutuhkan header `Authorization: Bearer <access_token>`.

### 11.1 `GET /erapor/context`

Dipanggil saat membuka e-Rapor dan saat pull-to-refresh.

Response `200`:

```json
{
  "role": "GURU",
  "teacher_id": "6f1c2a7e-8f0d-4f4e-9a6b-1c2d3e4f5a6b",
  "is_homeroom_teacher": true,
  "is_subject_teacher": true,
  "subject_names": ["Matematika"],
  "grading_mode": "KKM",
  "academic_years": [
    {
      "id": "0b7e8f9a-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      "year_name": "2098/2099",
      "is_active": true
    }
  ],
  "rombels": [
    {
      "id": "3c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f",
      "name": "E2E Kelas 7B",
      "class_level": null,
      "academic_year_id": "0b7e8f9a-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      "is_homeroom": true
    }
  ]
}
```

Catatan:

- `role` bisa `GURU` atau `ADMIN`; mobile Guru hanya memakai `GURU`.
- Guru tanpa profil aktif mendapat `rombels: []`.
- `subject_names` hanya untuk badge; bukan sumber utama subject picker.
- Jangan memakai `/management/academic-years` atau `/management/rombels` untuk guru.

### 11.2 `GET /erapor/subjects`

Query:

| Param | Wajib | Nilai |
| --- | --- | --- |
| `academic_year_id` | Ya | UUID dari context |
| `rombel_id` | Ya | UUID dari context |
| `semester` | Tidak | `GANJIL`/`GENAP`; kirim untuk `has_grades` |

Response `200`: array.

```json
[
  {
    "id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
    "code": "MTK",
    "name": "Matematika",
    "category": "WAJIB",
    "sort_order": 1,
    "default_kkm": 70,
    "is_active": true,
    "in_schedule": true,
    "has_grades": true
  }
]
```

- Array kosong → empty state mapel.
- `in_schedule` menandakan mapel ada di jadwal kelas; `false` bisa berarti fallback.
- `default_kkm` dipakai untuk prefill KKM saat matrix belum punya KKM.

### 11.3 `GET /erapor/grades`

Query:

| Param | Wajib | Nilai |
| --- | --- | --- |
| `academic_year_id` | Ya | UUID |
| `semester` | Ya | `GANJIL`/`GENAP` |
| `rombel_id` | Ya | UUID |
| `subject_id` | Ya | UUID |

Response `200`:

```json
{
  "academic_year_id": "0b7e8f9a-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
  "semester": "GANJIL",
  "rombel_id": "3c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f",
  "subject_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
  "subject_name": "Matematika",
  "kkm": 70,
  "students": [
    {
      "student_id": "72e5f1a0-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      "full_name": "E2E Siswa",
      "nisn": "E2E-0001",
      "card_id": "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d",
      "status": "DRAFT",
      "knowledge_score": null,
      "skills_score": null,
      "final_score": 82,
      "predicate": "B",
      "description": "Baik"
    }
  ]
}
```

- `status` boleh `null` (belum ada rapor), `DRAFT`, atau `FINAL`.
- `knowledge_score`/`skills_score` relevan untuk K13; `final_score`/`predicate` relevan untuk semua mode.
- `kkm` bisa `null`; fallback ke `default_kkm` dari subject.

### 11.4 `GET /erapor/overview` (opsional)

Query: `academic_year_id`, `semester`, `rombel_id`.

Response `200`:

```json
{
  "students": 32,
  "cards": 10,
  "finalized": 0,
  "draft": 10,
  "subjects_with_grades": 3,
  "expected_subjects": 13,
  "last_updated": "2026-12-12T08:00:00Z"
}
```

Gunakan untuk progress kelas. Untuk guru mapel, angka tetap level kelas; beri label netral.

### 11.5 `PUT /erapor/grades`

Body umum:

```json
{
  "academic_year_id": "0b7e8f9a-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
  "semester": "GANJIL",
  "rombel_id": "3c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f",
  "subject_id": "9a8b7c6d-5e4f-3a2b-1c0d-9e8f7a6b5c4d",
  "kkm": 70,
  "entries": [
    {
      "student_id": "72e5f1a0-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      "final_score": 82,
      "description": "Baik"
    }
  ]
}
```

Aturan payload:

- `kkm` hanya dikirim relevan untuk mode `KKM`; boleh `null` agar server memakai default subject.
- K13: kirim `knowledge_score` dan/atau `skills_score`.
- Merdeka/KKM: kirim `final_score`.
- `description` opsional, maksimal 1.000 karakter.
- `entries` min 1, max 500, tidak boleh duplikat `student_id`.
- Sertakan hanya baris dirty. Baris yang tidak dikirim tidak berubah.
- Untuk mengosongkan nilai/deskripsi, kirim entry dengan field kosong/`null`; server menghapus baris mapel jika semua field kosong.
- Jangan mengirim entry untuk siswa di luar rombel.

Response `200`:

```json
{
  "saved_count": 1,
  "cleared_count": 0,
  "cards_created": 0,
  "items": []
}
```

- `items` saat ini kosong; jangan bergantung padanya.
- Setelah sukses, refetch `GET /erapor/grades` dan `GET /erapor/overview`.

### 11.6 Error map

| Status | Detail contoh | Penanganan mobile |
| --- | --- | --- |
| 401 | Token tidak valid | Logout/login existing |
| 403 | `Anda tidak memiliki akses ke kelas ini untuk e-Rapor` | Refresh context; kembali ke pilihan valid |
| 403 | `Anda tidak memiliki akses nilai untuk mata pelajaran ini di kelas tersebut` | Refresh subjects; kembali |
| 404 | `Tahun ajaran tidak ditemukan` / `Rombel tidak ditemukan` / `Mata pelajaran tidak ditemukan` | Refresh context, toast |
| 409 | `Rapor sudah final untuk: ...` | Refetch matrix; banner final; read-only |
| 409 | `Rapor tercatat di rombel lain untuk: ...` | Refetch; hubungi Admin |
| 422 | `Ada siswa yang tidak ditemukan atau tidak aktif` | Refetch matrix; error |
| 422 | `Ada siswa yang bukan anggota rombel yang dipilih` | Refetch matrix; error |
| 422 | Validasi Pydantic (array) | Tampilkan pesan umum + error field bila bisa dipetakan |
| 5xx | — | Error umum; dirty state dipertahankan; coba lagi |

### 11.7 Endpoint yang tidak boleh dipakai mobile Guru

| Endpoint | Alasan |
| --- | --- |
| `GET /erapor/profile` | Admin-only; mobile memakai `context.grading_mode` |
| `GET/PUT /erapor/paper-settings` | Pengaturan kertas Admin/web |
| `GET /erapor/cards*` | Editor/daftar rapor lengkap Admin |
| `PUT/DELETE /erapor/cards/{student_id}` | Catatan wali, kehadiran, ekstrakurikuler Admin |
| `/erapor/cards/{student_id}/pdf` | Review/unduh PDF dilakukan di halaman web (termasuk modal Review Rapor wali kelas); mobile tidak menyediakan PDF |
| `/erapor/homeroom/*` | Rekap wali kelas di halaman web; tidak diperlukan oleh aplikasi mobile |
| `POST /erapor/cards/{student_id}/finalize` | Finalisasi Admin |
| `POST /erapor/cards/finalize-bulk` | Finalisasi massal per rombel Admin |
| `POST /erapor/cards/{student_id}/reopen` | Reopen Admin |
| `POST /erapor/batch-pdf` | Batch PDF Admin |
| `/management/*` | Master data Admin; mobile hanya memakai `/erapor/*` |

Jika menemukan kebutuhan data yang tidak tersedia di endpoint mobile, jangan mengambilnya dari endpoint Admin; ajukan perubahan kontrak backend.

---

## 12. Model Data Mobile

```ts
export type Semester = "GANJIL" | "GENAP";
export type GradingMode = "K13" | "MERDEKA" | "KKM";

export type ERaporRombel = {
  id: string;
  name: string;
  class_level: string | null;
  academic_year_id: string | null;
  is_homeroom: boolean;
};

export type ERaporContext = {
  role: "ADMIN" | "GURU";
  teacher_id: string | null;
  is_homeroom_teacher: boolean;
  is_subject_teacher: boolean;
  subject_names: string[];
  grading_mode: GradingMode;
  academic_years: { id: string; year_name: string; is_active: boolean }[];
  rombels: ERaporRombel[];
};

export type ERaporSubject = {
  id: string;
  code: string;
  name: string;
  category: string;
  sort_order: number;
  default_kkm: number | null;
  is_active: boolean;
  in_schedule: boolean;
  has_grades: boolean;
};

export type ERaporStudentGrade = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_id: string | null;
  status: "DRAFT" | "FINAL" | null;
  knowledge_score: number | null;
  skills_score: number | null;
  final_score: number | null;
  predicate: string | null;
  description: string | null;
};

export type ERaporGradeMatrix = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  subject_name: string;
  kkm: number | null;
  students: ERaporStudentGrade[];
};

export type GradeEntryInput = {
  student_id: string;
  knowledge_score?: number | null;
  skills_score?: number | null;
  final_score?: number | null;
  description?: string | null;
};

export type SaveGradesInput = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  kkm?: number | null;
  entries: GradeEntryInput[];
};
```

---

## 13. State & Cache

Rekomendasi query key (React Query atau equivalent):

```ts
["erapor", "context"]
["erapor", "subjects", yearId, rombelId, semester]
["erapor", "grades", yearId, semester, rombelId, subjectId]
["erapor", "overview", yearId, semester, rombelId]
```

Aturan:

- Context disimpan minimal 5 menit; pull-to-refresh manual.
- Setelah save sukses, invalidate `grades` dan `overview` untuk konteks tersebut.
- Jangan invalidate seluruh cache e-Rapor setiap kali mengetik.
- Saat rombel berubah: reset subject yang dipilih, batalkan dirty state (dengan konfirmasi), lalu fetch subjects.
- Saat semester berubah: refetch subjects/grades/overview; pertahankan tahun/rombel jika valid.
- Simpan snapshot nilai terakhir untuk menghitung dirty row.
- Jangan menyimpan token di AsyncStorage biasa; gunakan secure storage existing.

---

## 14. Analytics & KPI

### 14.1 Event

| Event | Properti | Catatan |
| --- | --- | --- |
| `erapor_open` | `role`, `is_homeroom`, `is_subject` | Saat layar context dibuka |
| `erapor_context_loaded` | `rombel_count`, `subject_count`, `grading_mode` | Jangan kirim nama siswa |
| `erapor_scope_empty` | `role` | Context kosong |
| `erapor_subject_selected` | `rombel_id`, `subject_id`, `is_homeroom_rombel` | ID saja |
| `erapor_grades_loaded` | `student_count`, `status_final_count` | Tanpa nama/nilai |
| `erapor_save_attempt` | `dirty_count`, `mode` | — |
| `erapor_save_success` | `saved_count`, `cleared_count`, `cards_created` | — |
| `erapor_save_error` | `status`, `error_code` | Tanpa nilai/deskripsi |
| `erapor_final_blocked` | `rombel_id`, `subject_id` | 409 |
| `erapor_validation_error` | `field`, `reason` | Tanpa nama siswa |

### 14.2 KPI

- Persentase guru yang membuka e-Rapor minimal sekali per minggu.
- Persentase save sukses dibanding save attempt.
- Waktu rata-rata dari membuka e-Rapor sampai save pertama.
- Jumlah error 403/409 per 100 save.
- Rasio guru yang menyelesaikan input per mapel/kelas.

Target awal pilot: save success ≥98%, error 403/409 ditangani tanpa crash, tidak ada laporan kehilangan data draft.

---

## 15. Test Plan

### 15.1 Unit test

- Mapping context → tampilan badge dan label wali.
- Auto-select tahun aktif dan rombel pertama.
- Filter subject berdasarkan response server (mobile tidak menghitung izin sendiri).
- Validasi nilai 0–100/2 desimal, deskripsi 1.000 karakter.
- Dirty tracking per field/baris.
- Payload builder per mode K13/Merdeka/KKM.
- Clear row mengirim null.
- Error mapping 401/403/404/409/422/5xx.

### 15.2 Integration test (MSW/mock server)

- `GET /erapor/context` sukses/kosong.
- `GET /erapor/subjects` dengan `in_schedule` true/false.
- `GET /erapor/grades` status null/DRAFT/FINAL.
- `PUT /erapor/grades` sukses, 403, 409, 422, timeout.
- Refetch setelah sukses.
- Tidak ada request admin (`/management/*`, `/erapor/profile`, `/cards`).

### 15.3 Device/E2E

Gunakan backend E2E yang sudah menyediakan fixture guru:

| Akun | Peran | Fixture |
| --- | --- | --- |
| `e2e-guru` | Wali Kelas + Guru Mapel | Homeroom `E2E Kelas 7B`; Matematika di 7A/7F |
| `e2e-mapel` | Guru Mapel | IPA di 7C/7D |
| `e2e-wali` | Wali Kelas | Homeroom `E2E Kelas 7E` |

Kredensial hanya untuk backend E2E terisolasi: `e2e-guru/e2e-guru-pass`, `e2e-mapel/e2e-mapel-pass`, `e2e-wali/e2e-wali-pass`. Jangan memakai akun ini di production.

Skenario wajib:

1. Login `e2e-wali`; buka e-Rapor; badge **Wali Kelas**; pilih 7E; mapel Matematika dan IPA tampil; isi nilai; simpan; reload menampilkan nilai.
2. Login `e2e-mapel`; badge **Guru Mapel**; hanya 7C/7D; hanya IPA; kelas lain tidak tampil.
3. Login `e2e-guru`; badge **Wali Kelas + Guru Mapel**; 7B menampilkan semua mapel; 7F hanya Matematika; simpan keduanya.
4. Mode KKM: KKM per mapel, nilai, deskripsi; simpan.
5. Mode K13/Merdeka: field yang benar tampil; nilai akhir/predikat read-only.
6. Rapor final: buka mapel/kelas dengan status FINAL; banner read-only; simpan disabled.
7. Offline: matikan jaringan; simpan disabled; pull-to-refresh error; dirty state tetap.
8. Back dengan dirty: dialog konfirmasi.
9. 401: token kedaluwarsa → login.
10. 403/404: context invalid → kembali ke pilihan valid.

### 15.4 Manual QA

- Android kecil, Android besar, iPhone kecil, iPhone besar.
- Keyboard terbuka, mode gelap, font besar, rotasi.
- Simpan dengan 1, 10, 30, dan 500 siswa (jika memungkinkan).
- Jaringan lambat/timeout.
- Dua akun guru berbeda pada satu perangkat (logout/login).
- Tidak ada log token/nilai.

---

## 16. Acceptance Criteria

- [ ] Menu E-Rapor tampil untuk role Guru dan dapat dibuka.
- [ ] Context dimuat dari `GET /erapor/context`; badge peran benar.
- [ ] Wali kelas melihat semua mapel di rombelnya.
- [ ] Guru mapel hanya melihat mapel dan kelas yang diizinkan server.
- [ ] Peran gabungan berjalan otomatis tanpa mode ganda.
- [ ] Fallback mapel tanpa jadwal berjalan dan kelas yang tersedia sesuai server.
- [ ] K13/Merdeka/KKM menampilkan field dan payload yang benar.
- [ ] Nilai tersimpan, reload menampilkan nilai server, dan overview ter-refresh.
- [ ] Nilai/predikat dihitung server; mobile tidak menghitung sendiri.
- [ ] Rapor final read-only dan percobaan simpan ditolak dengan pesan jelas.
- [ ] 401/403/404/409/422/5xx memiliki penanganan yang teruji.
- [ ] Tidak ada aksi finalisasi, catatan wali, kehadiran, ekstrakurikuler, PDF, atau pengaturan kertas.
- [ ] Dirty state tidak hilang saat error jaringan.
- [ ] Tombol/input memenuhi target sentuh 44 px dan label aksesibilitas.
- [ ] Tidak ada token/data nilai di analytics atau log.

---

## 17. Rencana Rilis & Rollout

| Tahap | Aktivitas | Gate |
| --- | --- | --- |
| 1. Development | Implementasi layar, API client, state, analytics | Unit + integration tests lulus |
| 2. Internal QA | Device matrix, error injection, KKM/K13/Merdeka | Semua skenario §15.3 lulus |
| 3. Pilot | 3–5 guru (wali, mapel, gabungan) di satu sekolah | Save success ≥98%, tidak ada data loss |
| 4. Rollout | Semua guru | Feature flag aktif; monitoring error |

Feature flag yang disarankan: `erapor_mobile_enabled`. Bila mati, menu E-Rapor tidak tampil dan deep link diarahkan ke home.

---

## 18. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Guru salah memilih kelas/mapel | Nilai masuk ke konteks salah | Konfirmasi header mapel/kelas; scope server; label rombel wali |
| Rapor final diedit | Save gagal berulang | Deteksi status FINAL di matrix; read-only + banner |
| Jaringan buruk | Dirty state hilang | Simpan state lokal sampai sukses; jangan reset saat error |
| Perbedaan persepsi KKM | Salah field | Field KKM hanya untuk mode KKM; prefill default |
| Kebocoran data nilai | Privasi | HTTPS, bearer token, tidak log nilai/nama ke analytics |
| Duplikasi submit | Data ganda/tidak konsisten | Disable tombol selama request; PUT idempotent untuk nilai sama |
| Guru tanpa profil Teacher | Tidak bisa input | Empty state + panduan Admin |
| Mapel fallback membuka banyak kelas | Guru bingung | Badge/label “di luar jadwal” dan bantuan kontekstual |

---

## 19. Dependensi & Pertanyaan yang Sudah Diputuskan

### 19.1 Dependensi

- Backend e-Rapor scoped sudah tersedia.
- Auth mobile existing (bearer token).
- API client mobile existing.
- Komponen form/list mobile existing.
- Fixture E2E backend untuk guru.

### 19.2 Keputusan

1. **Mobile hanya untuk Guru**, Admin tetap web.
2. **Tidak ada finalisasi mobile** pada fase ini.
3. **Tidak ada catatan wali/kehadiran/ekstrakurikuler** pada fase ini.
4. **Tidak ada offline write queue**; hanya read cache.
5. **Tidak ada tabel/migrasi baru**.
6. **Peran gabungan otomatis union**, bukan toggle.
7. **KKM diisi sekali per mapel/kelas**, bukan per siswa.

---

## 20. Lampiran — Urutan Request

```mermaid
sequenceDiagram
    autonumber
    participant G as Guru (Mobile)
    participant API as FastAPI
    G->>API: POST /auth/login (existing)
    API-->>G: access_token + user
    G->>API: GET /erapor/context
    API-->>G: role, flags, years, rombels
    G->>API: GET /erapor/subjects?year&rombel&semester
    API-->>G: subjects yang boleh dinilai
    G->>API: GET /erapor/grades?year&semester&rombel&subject
    API-->>G: matrix siswa + nilai
    G->>API: GET /erapor/overview?year&semester&rombel
    API-->>G: progress kelas
    G->>API: PUT /erapor/grades {subject, entries dirty}
    API-->>G: saved_count, cleared_count, cards_created
    G->>API: GET /erapor/grades (refresh)
    API-->>G: matrix terbaru
```

---

## 21. Definition of Done

- Semua FR prioritas M terimplementasi.
- Semua acceptance criteria §16 terpenuhi.
- Unit, integration, dan device E2E lulus.
- Tidak ada akses endpoint admin dari layar guru.
- Analytics tidak memuat data pribadi/nilai.
- Dokumentasi API/client diperbarui di repo mobile.
- Feature flag dan rollback plan tersedia.
- Demo kepada Product Owner dan perwakilan guru disetujui.

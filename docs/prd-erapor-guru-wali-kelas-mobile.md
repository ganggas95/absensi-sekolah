# PRD — E-Rapor Guru & Wali Kelas untuk Aplikasi Mobile

| Field | Nilai |
| --- | --- |
| Nama dokumen | PRD E-Rapor Guru & Wali Kelas — Mobile |
| Versi | 2.0 (Draft) |
| Tanggal | 15 Desember 2026 |
| Status | Draft untuk review tim mobile |
| Pemilik | Tim Produk Absensi SMPI Bina Cendekia Aqwam |
| Platform | Android & iOS — React Native / Expo |
| Target rilis | Rilis aplikasi mobile tahap berikutnya |
| Prasyarat backend | Endpoint e-Rapor ter-scope, rekap wali kelas, review PDF, dan skala interval sudah tersedia; migrasi sampai `0022_interval_length` |
| Menggantikan | [PRD Input Nilai E-Rapor — Mobile Guru](prd-erapor-guru-mobile.md) v1.0 |
| Dokumen terkait | [Rencana E-Rapor](rencana-e-rapor.md), [Spesifikasi API](fastapi_endpoints_specification.md), [Arsitektur & Skema DB](architecture_and_database_schema.md), [PRD Sesi Absensi Mobile](prd-buka-tutup-sesi-absensi-mobile.md), [PRD Absensi Wajah Mobile](prd-absensi-wajah-mobile-guru.md) |

### Status implementasi per 15 Desember 2026

| Layer | Status |
| --- | --- |
| Scope guru (wali kelas, guru mapel, peran gabungan) | **Selesai** di backend |
| Endpoint e-Rapor guru (`/context`, `/subjects`, `/grades`, `/overview`) | **Selesai** |
| Input nilai dengan KKM + Panjang Interval dan legenda interval | **Selesai** di backend dan web |
| Rekap wali kelas (kehadiran, kepribadian, catatan) | **Selesai** di backend dan web |
| Review/unduh PDF rapor untuk wali kelas | **Selesai** di backend dan web |
| Halaman web Input Nilai dan Rekap Wali Kelas | **Selesai** |
| Finalisasi, reopen, pengaturan kertas/PDF, batch PDF, master data | **Web Admin** — bukan fitur mobile |
| Aplikasi mobile Guru | **Belum** — ruang lingkup PRD ini |
| Migrasi database | `0022_interval_length` sudah tersedia; PRD ini tidak menambah migrasi |

> Dokumen ini menggantikan PRD Input Nilai v1.0. Perubahan utamanya: (1) KKM kini dapat dipasangkan dengan **Panjang Interval**; (2) wali kelas dapat mengisi rekap dan melihat PDF rapor dari mobile; (3) batasan lama yang menyatakan rekap wali kelas dan PDF hanya di web dicabut untuk peran yang berwenang. Backend tetap menjadi sumber kebenaran untuk scope, nilai, predikat, dan status rapor.

---

## 1. Ringkasan Eksekutif

Aplikasi mobile Guru saat ini berfokus pada absensi. Guru dan wali kelas masih harus membuka web untuk mengisi nilai, mengisi rekap kehadiran/kepribadian/catatan, dan memeriksa rapor siswa.

PRD ini menambahkan dua modul khusus guru ke aplikasi mobile:

1. **Input Nilai E-Rapor** — guru mengisi nilai per kelas/mapel, termasuk skala **KKM + Panjang Interval** yang baru dan legenda interval A–D di layar input.
2. **Rekap Wali Kelas** — wali kelas mengisi Sakit/Izin/Alpa, nilai kepribadian, catatan wali kelas, serta membuka pratinjau dan membagikan PDF rapor siswa di kelasnya.

Akses mengikuti aturan server yang sudah berjalan:

1. **Wali kelas** dapat mengisi semua mapel di kelasnya dan menggunakan Rekap Wali Kelas untuk kelas tersebut.
2. **Guru mapel** dapat mengisi mapel yang diampu pada kelas yang dijadwalkan KBM untuknya.
3. Jika mapel yang diampu belum dijadwalkan sama sekali pada tahun ajaran tersebut, semua kelas pada tahun itu dibuka untuk mapel tersebut.
4. Guru dengan **kedua peran** mendapatkan gabungan izin tanpa memilih mode.
5. Dari mobile, hanya wali kelas untuk siswa tersebut yang boleh membuka rekap dan PDF rapor; guru mapel yang mengajar di kelas yang sama tidak memperoleh akses. Admin tetap memakai web.

Admin sekolah tetap memakai web untuk finalisasi, membuka kembali rapor, mengatur kertas, dan mengelola data induk. Mobile tidak menawarkan aksi-aksi tersebut.

---

## 2. Latar Belakang & Masalah

### 2.1 Kondisi saat ini

- Web sudah menyediakan Input Nilai untuk guru dengan scope yang benar, termasuk KKM dan Panjang Interval.
- Web sudah menyediakan halaman **Rekap Wali Kelas** untuk mengisi Sakit/Izin/Alpa, kepribadian (Kelakuan, Kerajinan, Kerapian), catatan wali kelas, dan membuka PDF rapor.
- Aplikasi mobile Guru belum memiliki alur tersebut; guru harus berpindah perangkat atau menunggu kembali ke ruang guru.

### 2.2 Masalah pengguna

| Masalah | Dampak |
| --- | --- |
| Input nilai harus dibuka di laptop | Input tertunda dan menumpuk di akhir semester |
| Wali kelas harus mencatat rekap dan catatan di web | Rekap terhambat saat guru berada di kelas atau di luar ruang guru |
| Rapor siswa tidak dapat diperiksa cepat dari HP | Wali kelas terlambat menemukan nilai/catatan yang perlu diperbaiki |
| KKM dan Panjang Interval tidak terlihat saat mengisi nilai di HP | Guru sulit memastikan nilai masuk band A/B/C/D yang benar |
| Guru mapel dan wali kelas berbagi kelas yang sama | Risiko salah membuka data rekap/PDF yang bukan haknya |
| Rapor yang sudah final tidak boleh diubah | Guru perlu umpan balik jelas sebelum mencoba menyimpan |

### 2.3 Peluang

- Backend sudah memiliki scope guru, endpoint rekap wali kelas, akses PDF, dan metadata skala interval.
- Mobile dapat menjadi alat kerja harian: input nilai tepat setelah kelas, rekap wali kelas di sela mengajar, dan pemeriksaan rapor sebelum pulang.
- Dengan memakai API yang sama dengan web, aturan akses dan perhitungan predikat tidak perlu ditulis ulang.

---

## 3. Tujuan & Metrik Keberhasilan

| ID | Tujuan | Ukuran keberhasilan |
| --- | --- | --- |
| G-01 | Guru dapat mengisi nilai e-Rapor dari mobile | 100% guru pilot dapat menyimpan nilai dari HP tanpa membuka web |
| G-02 | Wali kelas dapat mengisi rekap siswa dari mobile | Minimal 90% siswa pada kelas pilot memiliki rekap yang diisi lewat mobile |
| G-03 | Wali kelas dapat memeriksa dan membagikan PDF rapor | Wali kelas pilot dapat membuka PDF dan membagikannya tanpa keluar aplikasi |
| G-04 | Skala KKM + Panjang Interval konsisten dengan web | Contoh KKM 60 / interval 13,3 menghasilkan band yang sama di web, mobile, dan predikat server |
| G-05 | Tidak ada akses lintas kelas atau lintas peran | 0 penyimpanan rekap/PDF yang berhasil untuk kelas yang bukan milik wali kelas |
| G-06 | Data guru tidak hilang saat error | Save success ≥98% pada pilot; perubahan draft tidak hilang saat jaringan gagal |
| G-07 | Admin tetap memegang dokumen resmi | 0 aksi finalisasi, reopen, pengaturan kertas, atau batch PDF dari mobile |

---

## 4. Ruang Lingkup

### 4.1 Termasuk ruang lingkup

1. Menu **E-Rapor** untuk akun Guru:
   - **Input Nilai** untuk semua guru;
   - **Rekap Wali Kelas** untuk guru yang ditugaskan sebagai wali kelas (layar menampilkan empty state bila tidak ada penugasan).
2. Layar Input Nilai:
   - memilih tahun ajaran, semester, rombel, dan mapel sesuai scope server;
   - input nilai sesuai mode `K13`, `MERDEKA`, atau `KKM`;
   - input KKM dan **Panjang Interval** pada mode KKM;
   - legenda interval A–D yang diperbarui saat KKM/Panjang Interval diisi;
   - validasi, status rapor, simpan, dan pemulihan setelah error.
3. Layar Rekap Wali Kelas:
   - memilih tahun ajaran, semester, dan kelas wali;
   - daftar siswa dengan status rapor, rekap kehadiran, kepribadian, dan catatan;
   - editor rekap per siswa;
   - state terkunci untuk rapor final, siswa bermasalah rombel, atau siswa tanpa rapor.
4. Review Rapor:
   - tombol Review Rapor dari kartu siswa wali kelas;
   - pratinjau PDF dengan autentikasi;
   - membagikan PDF melalui share sheet perangkat.
5. State loading, kosong, error, offline, dirty, sukses, dan konfirmasi.
6. Analytics, aksesibilitas, dan test plan.

### 4.2 Tidak termasuk ruang lingkup

- Finalisasi dan membuka kembali rapor.
- Mengubah mode penilaian tahun ajaran, pengaturan kertas/margin, ukuran PDF, atau template rapor.
- Manajemen data induk (mapel, siswa, rombel, guru, pengguna, ekstrakurikuler).
- Mengubah default KKM/Panjang Interval mapel. Default tetap diatur Admin lewat web; mobile hanya memakai nilainya.
- Editor rapor Admin lengkap dan input ekstrakurikuler.
- Batch PDF atau mencetak langsung ke printer.
- Sinkronisasi otomatis Sakit/Izin/Alpa dari sesi absensi. Angka rekap adalah input manual wali kelas.
- Mode offline dengan antrean penyimpanan; mobile hanya boleh membaca cache.
- Impor Excel, portal siswa/orang tua, multi-sekolah.
- Perubahan menu/endpoint backend yang sudah tersedia.
- Menambah tabel “Skala penilaian”/Tujuan Pembelajaran ke PDF rapor. Review Rapor memakai PDF yang sudah ada.

---

## 5. Pengguna, Peran & Hak Akses

| Persona | Kebutuhan utama | Hak akses |
| --- | --- | --- |
| **Wali kelas** | Input semua mapel di kelasnya; isi rekap siswa; periksa PDF rapor | Rombel dengan `homeroom_teacher_id` = user; seluruh mapel di rombel tersebut untuk Input Nilai; rekap dan PDF hanya untuk rombel tersebut |
| **Guru mapel** | Input mapel yang diampu di kelas yang diajar | Subject di `teacher_subjects` + kelas dari jadwal KBM (atau fallback kelas satu tahun bila mapel belum dijadwalkan) |
| **Wali kelas + guru mapel** | Semua kebutuhan di atas dalam satu akun | Gabungan otomatis; tidak ada toggle mode |
| **Admin** | Finalisasi, pengaturan, data induk | Tetap di web; bukan target aplikasi mobile |
| **Siswa/orang tua** | Tidak berinteraksi | — |

### 5.1 Matriks fitur

| Fitur | Wali kelas | Guru mapel | Peran gabungan | Admin |
| --- | --- | --- | --- | --- |
| Input Nilai | Semua mapel di kelas wali | Hanya mapel dan kelas yang diizinkan | Gabungan scope | Web |
| KKM/Panjang Interval per mapel | Ya, mode KKM | Ya, mode KKM | Ya, mode KKM | Admin mengatur default mapel |
| Rekap Wali Kelas | Ya, kelasnya | Tidak | Ya, kelasnya | Web |
| Review/PDF Rapor | Ya, siswa di kelasnya | Tidak | Ya, siswa di kelasnya | Web |
| Finalisasi, reopen, pengaturan, batch PDF | Tidak | Tidak | Tidak | Web |

- Menu **Input Nilai** dan **Rekap Wali Kelas** tampil di grup E-Rapor untuk akun Guru. Bila guru tidak ditugaskan sebagai wali kelas, layar Rekap menampilkan empty state dan tidak memuat data kelas mana pun.
- Mobile hanya untuk role `GURU` dengan profil `Teacher` aktif. Sesi Admin tidak menampilkan modul ini.
- Semua pembatasan dihitung server. Mobile tidak boleh menganggap penyembunyian menu sebagai keamanan.
- Bila `Teacher` tidak aktif atau scope kosong, tampilkan panduan menghubungi Admin.

---

## 6. Istilah

| Istilah | Definisi |
| --- | --- |
| **Rombel** | Kelompok belajar/kelas. |
| **Wali kelas** | Guru yang `rombels.homeroom_teacher_id`-nya menunjuk ke akun tersebut. |
| **Guru mapel** | Guru yang memiliki `teacher_subjects` untuk suatu mapel. |
| **Jadwal KBM** | `schedule_events` tipe `KBM`; menentukan kelas tempat guru mengajar. |
| **KKM** | Kriteria Ketuntasan Minimal. Batas bawah band C pada aturan interval. |
| **Panjang Interval** | Lebar interval dalam poin nilai, diisi desimal. Dipakai bersama KKM untuk membentuk band C dan B. |
| **KKM mode** | Mode penilaian yang memungkinkan guru mengisi KKM dan Panjang Interval untuk mapel/kelas. |
| **Aturan interval KKM** | Aturan predikat baru ketika KKM dan Panjang Interval tersedia: D < KKM, C ≤ KKM + PI, B ≤ KKM + 2×PI, A selebihnya. |
| **Aturan KKM lama** | Aturan yang berlaku bila Panjang Interval kosong: A ≥ KKM+10, B ≥ KKM, C ≥ KKM−10, D < KKM−10. |
| **Rekap Wali Kelas** | Isian per siswa: Sakit, Izin, Alpa, Kelakuan, Kerajinan, Kerapian, dan catatan wali kelas. |
| **Rapor final** | Rapor berstatus `FINAL`; tidak dapat diubah. Wali kelas tetap dapat melihat pratinjau PDF. |
| **Rombel conflict** | Rapor siswa tersimpan di rombel lain; rekap dikunci dan tombol Review disembunyikan. |
| **Dirty** | Perubahan yang belum disimpan. |
| **Review Rapor** | Membuka pratinjau PDF rapor siswa yang sudah ada. |

---

## 7. Aturan Skala Nilai (KKM, Panjang Interval, Predikat)

Bagian ini berlaku sama untuk web dan mobile. Mobile menampilkan legenda sebagai informasi; **predikat final yang disimpan selalu dihitung server**.

### 7.1 Sumber nilai

- Pada mode KKM, guru dapat mengisi **KKM** dan **Panjang Interval** per mapel/kelas. Nilai matriks (`kkm`, `interval_length`) dipakai lebih dulu, lalu default mapel (`default_kkm`, `default_interval_length`), lalu kosong.
- Pada mode K13/Merdeka, tidak ada input KKM/Panjang Interval. Legenda memakai default mapel; jika default kosong, berlaku aturan fallback.
- KKM opsional dengan rentang 0–100. Panjang Interval opsional dengan rentang lebih dari 0 sampai 100. Keduanya maksimal dua angka desimal.
- Nilai yang dikirim hanya berlaku untuk simpan tersebut; mobile tidak mengubah default mapel.

### 7.2 Aturan saat KKM dan Panjang Interval tersedia

```
b1 = bulatkan_setengah_ke_atas(KKM + Panjang Interval)
b2 = bulatkan_setengah_ke_atas(KKM + 2 × Panjang Interval)

D jika nilai < KKM
C jika KKM ≤ nilai ≤ b1
B jika b1 < nilai ≤ b2
A jika nilai > b2
```

Contoh KKM 60 dan Panjang Interval 13,3:

| Label | Rentang |
| --- | --- |
| D | < 60 |
| C | 60 ≤ x ≤ 73 |
| B | 73 < x ≤ 87 |
| A | 87 < x ≤ 100 |

- `b1` dan `b2` dibulatkan ke bilangan bulat terdekat dengan pembulatan setengah ke atas. KKM tidak dibulatkan; KKM dan Panjang Interval dinormalkan ke dua angka desimal sebelum perhitungan.
- Label yang tidak mungkin dicapai karena batas melewati 0–100 tidak ditampilkan di legenda (misalnya KKM 99 + interval 5 hanya menghasilkan D dan C).
- Legenda memakai urutan D, C, B, A (rendah ke tinggi) dan label hanya huruf A–D.
- Format rentang menampilkan batas secara eksplisit, misalnya `60 ≤ x ≤ 73` dan `73 < x ≤ 87`. `x` adalah nilai siswa. Untuk pembaca layar, gunakan kalimat seperti “Nilai C: 60 sampai 73”.

### 7.3 Aturan bila Panjang Interval tidak ada

- Bila KKM ada tetapi Panjang Interval kosong, aturan lama tetap berlaku: `A ≥ KKM+10`, `B ≥ KKM`, `C ≥ KKM−10`, `D < KKM−10`.
- Bila KKM juga kosong, fallback tetap 90/80/70.
- Ini menjaga data dan rapor lama yang belum memiliki Panjang Interval.

### 7.4 Sumber kebenaran dan sinkronisasi

- Server mengirim metadata aturan lewat `predicate_rule` pada `GET /erapor/context`, termasuk `interval_rule` dengan jenis `KKM_INTERVAL` dan metode pembulatan `INTEGER_HALF_UP`.
- Mobile boleh menyusun legenda dari KKM + Panjang Interval + metadata tersebut. Jika metadata aturan interval tidak tersedia atau jenisnya tidak dikenal, jangan mengarang aturan baru.
- Mobile tidak boleh menghitung lalu menyimpan predikat sendiri. Setelah simpan, tampilkan `predicate` dari server.
- Nilai KKM dan Panjang Interval tersimpan pada baris mapel tiap siswa. Karena itu, **bila skala berubah, seluruh siswa aktif pada mapel/kelas harus ikut dikirim** agar semua baris memakai skala baru. Bila hanya nilai/deskripsi siswa yang berubah, cukup kirim baris yang berubah.
- Bila ada siswa dengan rapor `FINAL`, layar Input Nilai menjadi read-only dan simpan dinonaktifkan; ini mencegah campuran skala dan mematuhi penolakan server.

---

## 8. Alur Pengguna

### 8.1 Navigasi

```
Login Guru
  └─ Menu E-Rapor
       ├─ Input Nilai        (semua guru; data sesuai scope)
       └─ Rekap Wali Kelas   (semua guru; kosong bila bukan wali kelas)
```

- Pertahankan label web: **Input Nilai** dan **Rekap Wali Kelas**.
- Peran gabungan tidak perlu memilih “mode wali” atau “mode guru”. Scope ditentukan oleh rombel dan mapel yang dipilih.

### 8.2 Input Nilai

1. Buka Input Nilai → muat `GET /erapor/context`.
2. Pilih tahun ajaran (default aktif), semester (default Ganjil), rombel, dan mapel.
3. Muat `GET /erapor/grades` dan `GET /erapor/overview`.
4. Tampilkan field sesuai mode:
   - K13: Pengetahuan, Keterampilan, deskripsi; nilai akhir dan predikat dari server.
   - Merdeka: Nilai Akhir, deskripsi; predikat dari server.
   - KKM: KKM, Panjang Interval, Nilai, deskripsi; predikat dari server.
5. Saat mode KKM, tampilkan legenda interval di dekat field skala. Legenda diperbarui langsung saat KKM/Panjang Interval berubah.
6. Isi nilai/deskripsi. Tombol simpan aktif bila ada perubahan dan tidak ada siswa `FINAL`.
7. Simpan → `PUT /erapor/grades`. Selama proses tombol nonaktif. Setelah sukses, muat ulang matriks dan overview.
8. Jika jaringan gagal, perubahan lokal tetap ada. Jika server menolak karena rapor final, refetch dan masuk state read-only.

### 8.3 Perubahan skala

1. Guru mengubah KKM atau Panjang Interval di mode KKM.
2. Legenda langsung menampilkan istilah dan band baru.
3. Saat simpan, mobile mengirim semua siswa aktif pada mapel/kelas agar KKM/Panjang Interval tidak berbeda antar baris.
4. Setelah sukses, semua predikat berasal dari server. Jangan menampilkan predikat hasil hitungan lokal sebelum response server tiba.

### 8.4 Rekap Wali Kelas

1. Buka Rekap Wali Kelas → muat `GET /erapor/homeroom/context`.
2. Pilih tahun ajaran, semester, dan kelas wali.
3. Muat `GET /erapor/homeroom/students`.
4. Daftar siswa menampilkan nama, NISN, status, ringkasan Sakit/Izin/Alpa, serta tombol **Review Rapor** (jika ada rapor dan tidak ada konflik rombel) dan **Isi Rekap**.
5. Buka editor rekap dalam bottom sheet/full-screen modal:
   - Sakit, Izin, Alpa;
   - Kelakuan, Kerajinan, Kerapian;
   - Catatan wali kelas.
6. Validasi lalu simpan melalui `PUT /erapor/homeroom/students/{student_id}`. Setelah sukses, muat ulang daftar siswa dan tutup editor.
7. Jika siswa `FINAL` atau `rombel_conflict`, tampilkan data secara read-only tanpa tombol simpan. Jika konflik rombel, Review Rapor tidak tersedia.

### 8.5 Review Rapor

1. Guru membuka **Review Rapor** dari kartu siswa wali kelas.
2. Mobile mengunduh PDF melalui `GET /erapor/cards/{student_id}/pdf` dengan header `Authorization`.
3. PDF ditulis ke file sementara di cache aplikasi lalu ditampilkan di layar pratinjau.
4. Pengguna dapat **Bagikan PDF** lewat share sheet. Setelah ditutup, file sementara dihapus.
5. Jika PDF belum ada, tampilkan “Rapor siswa belum dibuat” dan nonaktifkan Review. Jika server menolak, tampilkan pesan akses.

### 8.6 Konfirmasi meninggalkan layar

Jika ada perubahan yang belum disimpan pada Input Nilai atau editor Rekap, kembali/berganti konteks harus memunculkan dialog konfirmasi. Perubahan tidak boleh hilang karena error jaringan.

---

## 9. Kebutuhan Fungsional

Prioritas: **M** = Must, **S** = Should, **C** = Could.

### 9.1 Akses & navigasi

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-NAV-01 | M | Grup E-Rapor menampilkan menu **Input Nilai** dan **Rekap Wali Kelas** untuk role Guru. |
| FR-NAV-02 | M | Mobile hanya untuk role `GURU`; menu dan aksi Admin tidak ditampilkan. |
| FR-NAV-03 | M | Peran gabungan tidak memakai toggle; scope berasal dari server. |
| FR-NAV-04 | M | Menu Rekap Wali Kelas dibuka untuk Guru; bila tidak ada penugasan wali, tampilkan empty state dan jangan memuat data kelas. |
| FR-NAV-05 | M | Jangan memakai endpoint manajemen Admin untuk membangun daftar kelas/mapel; semua daftar berasal dari endpoint e-Rapor ter-scope. |

### 9.2 Input Nilai

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-NIL-01 | M | Muat context dan default tahun aktif; semester Ganjil; tampilkan badge peran. |
| FR-NIL-02 | M | Pilih rombel dari `context.rombels`; label rombel wali; muat mapel melalui endpoint subjects. |
| FR-NIL-03 | M | Muat matriks nilai dan overview; tampilkan loading/empty/error. |
| FR-NIL-04 | M | Tampilkan field sesuai mode K13/Merdeka/KKM dan jangan menampilkan input yang tidak relevan. |
| FR-NIL-05 | M | Nilai 0–100 dengan maksimal dua desimal; deskripsi maksimal 1.000 karakter dengan counter. |
| FR-NIL-06 | M | Deteksi perubahan per siswa; tombol Simpan hanya aktif bila ada perubahan atau perubahan skala. |
| FR-NIL-07 | M | Bila ada siswa berstatus `FINAL`, tampilkan banner dan buat layar Input Nilai read-only; simpan nonaktif. |
| FR-NIL-08 | M | Simpan mengirim data sesuai aturan skala (lihat FR-SKL): hanya baris berubah, atau seluruh siswa bila skala berubah. |
| FR-NIL-09 | M | Setelah sukses, refetch matriks/overview, tampilkan `saved_count`/`cleared_count` yang relevan, dan reset dirty state. |
| FR-NIL-10 | M | Jika daftar siswa kosong, tampilkan “Belum ada siswa aktif”; jika mapel kosong, arahkan hubungi Admin. |
| FR-NIL-11 | M | Jangan menyediakan finalisasi, reopen, pengaturan kertas, batch PDF, atau editor rapor Admin. |
| FR-NIL-12 | M | Saat hanya baris tertentu dikirim, KKM/Panjang Interval yang disertakan harus sama dengan skala tersimpan; perubahan skala wajib mengikuti FR-SKL-09. |

### 9.3 Skala KKM & Panjang Interval

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-SKL-01 | M | Pada mode KKM, tampilkan input **KKM** dan **Panjang Interval** per mapel/kelas, bukan per siswa. |
| FR-SKL-02 | M | Prefill dari matriks (`kkm`, `interval_length`) atau default mapel; bila kosong, biarkan kosong. |
| FR-SKL-03 | M | Validasi KKM 0–100; Panjang Interval >0–100; keduanya maksimal dua desimal. Field desimal memakai keyboard desimal. Nilai tidak valid memblokir simpan. |
| FR-SKL-04 | M | Tampilkan legenda interval A–D yang diperbarui langsung saat KKM/Panjang Interval berubah. |
| FR-SKL-05 | M | Legenda mengikuti aturan §7, termasuk pembulatan batas dan label yang tidak mungkin dicapai; legenda tidak boleh berbeda dari predikat server. |
| FR-SKL-06 | M | Bila Panjang Interval kosong, tampilkan rentang lama (KKM + offset). Bila KKM kosong, tampilkan fallback 90/80/70. |
| FR-SKL-07 | M | Bila Panjang Interval diisi tanpa KKM, tampilkan petunjuk “Isi KKM agar Panjang Interval dapat dipakai”; jangan tampilkan band baru. |
| FR-SKL-08 | M | Pada mode K13/Merdeka, jangan tampilkan input skala; legenda memakai default mapel atau fallback. |
| FR-SKL-09 | M | Jika skala berubah, kirim seluruh siswa aktif pada mapel/kelas saat simpan. Jika hanya nilai/deskripsi berubah, kirim hanya baris berubah. |
| FR-SKL-10 | M | Jangan menghitung dan menyimpan predikat di klien. Legenda adalah informasi; predikat setelah simpan berasal dari server. |
| FR-SKL-11 | S | Tampilkan keterangan sumber skala, misalnya “KKM 60 · interval 13,3 · batas dibulatkan” atau “tanpa Panjang Interval”. |

### 9.4 Rekap Wali Kelas

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-RWK-01 | M | Muat `GET /erapor/homeroom/context`; pilih tahun ajaran, semester, dan kelas wali. Default tahun aktif, semester Ganjil, kelas pertama. |
| FR-RWK-02 | M | Muat `GET /erapor/homeroom/students` untuk kelas terpilih; tampilkan nama, NISN, status, Sakit/Izin/Alpa, dan tombol aksi. |
| FR-RWK-03 | M | Tampilkan status Belum ada rapor/Draft/Final/Rapor di kelas lain; status tidak boleh dibedakan hanya dengan warna. |
| FR-RWK-04 | M | Editor per siswa: Sakit/Izin/Alpa bilangan bulat 0–365; kepribadian memakai pilihan standar; catatan maksimal 2.000 karakter dengan counter. |
| FR-RWK-05 | M | Pilihan kepribadian: Sangat Baik, Baik, Cukup, Kurang. Nilai lama yang tidak dikenal tetap ditampilkan sampai diganti dan tidak boleh hilang diam-diam. |
| FR-RWK-06 | M | Sakit/Izin/Alpa adalah input manual; jangan menghitung otomatis dari sesi absensi. |
| FR-RWK-07 | M | Simpan satu siswa melalui `PUT /erapor/homeroom/students/{student_id}`; tombol nonaktif saat proses; data form dipertahankan jika gagal. |
| FR-RWK-08 | M | Untuk siswa `FINAL` atau `rombel_conflict`, rekap read-only; tombol simpan tidak tersedia. Tampilkan alasan yang sesuai. |
| FR-RWK-09 | M | Untuk siswa tanpa rapor, tombol Review tidak tampil; setelah rekap disimpan, server membuat rapor dan status diperbarui. |
| FR-RWK-10 | M | Jika siswa `rombel_conflict`, tombol Review Rapor tidak tampil. Jika rapor ada dan tidak ada konflik, Review tersedia untuk draft maupun final. |
| FR-RWK-11 | M | Muat ulang daftar siswa setelah simpan sukses; jangan menutup editor sebelum request berhasil. |
| FR-RWK-12 | M | Konfirmasi sebelum meninggalkan editor atau berganti siswa/kelas/semester/tahun saat ada perubahan belum disimpan. |
| FR-RWK-13 | S | Tampilkan ringkasan jumlah siswa dan jumlah rapor final pada header kelas. |

### 9.5 Review Rapor (PDF)

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-PDF-01 | M | Hanya wali kelas yang dapat membuka Review Rapor dari siswa di kelasnya. Jangan tampilkan aksi ini di Input Nilai. |
| FR-PDF-02 | M | Ambil PDF melalui endpoint terautentikasi dengan bearer token; jangan pernah menaruh token di URL. |
| FR-PDF-03 | M | Tampilkan state loading, error, “Coba lagi”, dan tombol Tutup. |
| FR-PDF-04 | M | Pratinjau memakai PDF viewer native/WebView yang menampilkan file lokal hasil unduhan, bukan iframe web. |
| FR-PDF-05 | M | Sediakan **Bagikan PDF** melalui share sheet perangkat. Penyimpanan ke Files/Drive mengikuti share sheet; jangan mengklaim file tersimpan permanen tanpa aksi pengguna. |
| FR-PDF-06 | M | Hapus file sementara saat viewer ditutup dan saat logout. Jangan menaruh PDF di direktori publik. |
| FR-PDF-07 | M | Tangani 401, 403, 404, dan jaringan gagal dengan pesan yang sesuai; tombol Review tidak boleh membuka PDF untuk siswa tanpa rapor. |
| FR-PDF-08 | S | Batalkan unduhan saat pengguna menutup layar; tampilkan progres untuk file besar. |

### 9.6 State, error, dan keamanan

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-ST-01 | M | Semua layar memiliki state loading, kosong, error, dan retry. |
| FR-ST-02 | M | Saat offline, tampilkan banner; simpan dan Review PDF nonaktif; perubahan lokal tidak hilang. |
| FR-ST-03 | M | 401 → alur login ulang existing. 403 → pesan akses dan refresh scope. 404 → data tidak ditemukan. 409 → refetch dan kunci. 422 → tampilkan error validasi. |
| FR-ST-04 | M | Simpan perlindungan token di secure storage existing; jangan mencatat token, nilai, catatan, atau isi PDF ke log/analytics. |
| FR-ST-05 | M | Jangan mengirim nama siswa, NISN, nilai, catatan, atau isi PDF ke analytics. |
| FR-ST-06 | M | Semua tombol aksi ≥44×44 px; field memiliki label screen reader yang menyebut nama siswa/mapel. |
| FR-ST-07 | M | Terapkan konfirmasi perubahan belum disimpan pada back button Android dan gestur back iOS. |
| FR-ST-08 | S | Gunakan virtualisasi daftar dan pagination/virtual scroll untuk kelas besar; jangan memblokir UI saat memuat PDF. |

---

## 10. UX / UI

### 10.1 Titik masuk

| Layar | Perubahan |
| --- | --- |
| Home/Dashboard Guru | Menu **E-Rapor** berisi shortcut Input Nilai dan Rekap Wali Kelas |
| Menu/drawer | Grup **E-Rapor**: **Input Nilai**, **Rekap Wali Kelas** |
| Layar absensi | Tidak diubah |

Tidak perlu menaruh tombol rekap di layar absensi. Navigasi tetap sederhana dan konsisten dengan menu web.

### 10.2 Input Nilai — mode KKM

```
┌────────────────────────────────────┐
│ ←  Input Nilai                     │
│ Matematika · Kelas 7B · Ganjil     │
│ [DRAFT] [Wali Kelas]               │
├────────────────────────────────────┤
│ SKALA NILAI                        │
│ KKM [ 60 ]   Panjang Interval [13,3]│
│ Interval nilai · KKM 60 · 13,3     │
│ D < 60     C 60 ≤ x ≤ 73          │
│ B 73 < x ≤ 87   A 87 < x ≤ 100    │
├────────────────────────────────────┤
│ Ani                                │
│ Nilai [ 73 ]                       │
│ Predikat C (server)                │
│ Deskripsi [.....................]  │
├────────────────────────────────────┤
│ Budi                               │
│ ...                                │
├────────────────────────────────────┤
│ [ Simpan Nilai (2) ]   sticky      │
└────────────────────────────────────┘
```

- Legenda ditempatkan tepat di bawah field skala, tetap terlihat di header area Input Nilai.
- Di layar sempit, empat band disusun dua kolom atau menjadi daftar ringkas; jangan memotong rentang tanpa tanda batas.
- Bila field skala tidak valid, ganti legenda dengan pesan validasi. Tombol simpan nonaktif.
- Mode K13/Merdeka mengikuti layout v1, tetapi legenda tetap tersedia sebagai informasi berdasarkan default mapel/fallback.

### 10.3 Rekap Wali Kelas

```
┌────────────────────────────────────┐
│ ←  Rekap Wali Kelas                │
│ [2099/2100 ▾] [Ganjil ▾] [7E ▾]   │
├────────────────────────────────────┤
│ 3 siswa · 1 final                  │
│                                    │
│ Ani                                │
│ NISN 123…                [DRAFT]   │
│ Sakit 3 · Izin 1 · Alpa 0          │
│ [ Review Rapor ]   [ Isi Rekap ]   │
│                                    │
│ Budi                               │
│ NISN 124…                [FINAL]   │
│ Sakit 0 · Izin 0 · Alpa 0          │
│ [ Review Rapor ]   [ Lihat Data ]  │
└────────────────────────────────────┘
```

- **Isi Rekap** membuka bottom sheet/full-screen modal berisi tiga kelompok field: Kehadiran, Kepribadian, Catatan. Tombol **Simpan Rekap** sticky di bawah.
- **Lihat Data** untuk siswa terkunci membuka data read-only; tombol simpan tidak ada.
- **Review Rapor** hanya muncul jika `card_id` ada dan `rombel_conflict` false.
- Jangan memakai accordion bertingkat di dalam kartu siswa; satu editor modal lebih ramah keyboard dan layar kecil.

### 10.4 Editor rekap per siswa

```
┌────────────────────────────────────┐
│  Rekap Ani                         │
│  NISN 123…                         │
├────────────────────────────────────┤
│  Kehadiran                         │
│  Sakit [ 3 ]  Izin [ 1 ]  Alpa [0] │
│                                    │
│  Kepribadian                       │
│  Kelakuan   [ Sangat Baik      ▾ ] │
│  Kerajinan  [ Baik             ▾ ] │
│  Kerapian   [ Cukup            ▾ ] │
│                                    │
│  Catatan wali kelas                │
│  [..............................]  │
│                              82/2000│
├────────────────────────────────────┤
│  [ Simpan Rekap ]   [ Batal ]      │
└────────────────────────────────────┘
```

- `Sakit/Izin/Alpa` memakai keyboard numerik dan hanya menerima bilangan bulat 0–365.
- Pilihan kepribadian memakai picker yang aksesibel; nilai lama ditampilkan sebagai “Nilai lama: ...”.
- Textarea catatan tumbuh sampai batas tertentu dan memiliki counter.
- Pesan error validasi ditempatkan di dekat field terkait.

### 10.5 Review Rapor

- Layar pratinjau penuh dengan header nama siswa, NISN, dan status rapor.
- Aksi utama: **Bagikan PDF**; aksi lain: **Tutup**.
- Saat memuat: indikator; saat gagal: pesan dan tombol **Coba lagi**.
- Jangan memaksa unduhan ke penyimpanan permanen; gunakan share sheet. Jika platform menyediakan “Simpan ke Files”, opsi itu cukup tersedia lewat share sheet.
- Untuk siswa `FINAL`, tampilkan badge `FINAL` pada header pratinjau.

### 10.6 State layar

| State | Tampilan |
| --- | --- |
| Memuat context/matriks/daftar siswa | Skeleton/loading |
| Scope kosong | Empty state + panduan menghubungi Admin |
| Tidak ada mapel | Empty state mapel |
| Tidak ada siswa aktif | Empty state siswa |
| Ada rapor FINAL di Input Nilai | Banner + form read-only |
| Ada dirty | Tombol simpan aktif + jumlah perubahan |
| Menyimpan | Tombol spinner; input nonaktif |
| Sukses | Toast + refetch data |
| Gagal jaringan | Banner error; dirty state dipertahankan |
| Offline | Banner “Tidak ada koneksi”; simpan/PDF nonaktif |
| Rekap final/konflik | Editor read-only/kunci + alasan |
| PDF memuat/gagal | Loading/error + Coba lagi |
| PDF siap | Viewer + Bagikan PDF |

### 10.7 Copywriting utama

| Konteks | Teks |
| --- | --- |
| Menu | **Input Nilai**, **Rekap Wali Kelas** |
| Judul rekap | **Rekap Wali Kelas** |
| Tombol | **Isi Rekap**, **Lihat Data**, **Simpan Rekap**, **Review Rapor**, **Bagikan PDF**, **Tutup** |
| Skala | **SKALA NILAI**, **KKM**, **Panjang Interval**, **Interval nilai** |
| Sumber skala | “KKM 60 · interval 13,3 · batas dibulatkan” / “tanpa Panjang Interval” |
| Error skala | “Panjang Interval harus lebih dari 0, maksimal 100, dengan maksimal dua angka desimal.” |
| PI tanpa KKM | “Isi KKM agar Panjang Interval dapat dipakai.” |
| Sukses nilai | “Nilai berhasil disimpan.” |
| Sukses rekap | “Rekap wali kelas berhasil disimpan.” |
| Rekap final | “Rapor sudah final sehingga rekap tidak dapat diubah.” |
| Konflik rombel | “Rapor siswa ini tercatat di kelas lain. Hubungi admin untuk memperbaikinya.” |
| Tidak ada kelas wali | “Belum ada kelas wali kelas. Hubungi admin bila penugasan belum diatur.” |
| PDF belum ada | “Rapor siswa belum dibuat.” |
| PDF gagal | “Pratinjau rapor gagal dimuat. Periksa koneksi lalu coba lagi.” |
| Dirty leave | “Batalkan perubahan? Perubahan yang belum disimpan akan hilang.” |

### 10.8 Adaptasi mobile dari web

| Web | Mobile |
| --- | --- |
| Modal Review Rapor dengan iframe | Layar pratinjau PDF native/WebView dari file lokal terautentikasi |
| Tombol Unduh PDF | **Bagikan PDF** lewat share sheet; simpan mengikuti platform |
| Daftar siswa dengan accordion | Kartu siswa + editor bottom sheet/full-screen modal |
| Filter horizontal di atas tabel | Selector tahun/semester/kelas yang mudah dijangkau |
| Form KKM dan Panjang Interval berdampingan | Field bertumpuk/dua kolom sesuai lebar layar, dengan keyboard desimal |
| Halaman web Rekap Wali Kelas | Layar mobile khusus dengan tombol Review yang sama |

### 10.9 Aksesibilitas

- Target sentuh minimum 44×44 px.
- Label screen reader: “KKM mapel”, “Panjang Interval mapel”, “Nilai {nama}”, “Sakit {nama}”, “Catatan wali kelas {nama}”.
- Legenda tidak hanya mengandalkan warna; setiap band memiliki label huruf dan rentang.
- Status `DRAFT`/`FINAL`/“Belum ada rapor” memiliki teks.
- Fokus keyboard/accessibility berpindah jelas di modal rekap; tombol simpan tetap terjangkau saat keyboard terbuka.
- PDF viewer memiliki label “Pratinjau rapor {nama}”.
- Format angka: input desimal memakai titik/koma sesuai locale keyboard; tampilan mengikuti locale Indonesia.

---

## 11. Aturan Bisnis & Otorisasi

| ID | Aturan |
| --- | --- |
| BR-01 | Mobile hanya untuk role `GURU` dengan profil `Teacher` aktif; Admin memakai web. |
| BR-02 | Wali kelas boleh menilai semua mapel di rombel `homeroom_teacher_id` miliknya. |
| BR-03 | Guru mapel hanya boleh menilai subject di `teacher_subjects`. |
| BR-04 | Kelas guru mapel ditentukan jadwal KBM miliknya, termasuk `additional_rombels`. |
| BR-05 | Jika mapel diampu tidak punya jadwal KBM sama sekali pada tahun ajaran, semua rombel tahun itu dibuka untuk mapel tersebut. |
| BR-06 | Jika mapel sudah dijadwalkan (termasuk oleh guru lain), guru tanpa jadwal yang sesuai tidak mendapat akses. |
| BR-07 | Peran gabungan = union scope; tidak ada mode terpisah. |
| BR-08 | Mobile mengizinkan Input Nilai, Rekap Wali Kelas, dan Review/PDF Rapor sesuai scope. Finalisasi, reopen, pengaturan kertas/PDF, batch PDF, ekstrakurikuler, dan master data tetap Admin/web. |
| BR-09 | Predikat memakai aturan KKM + Panjang Interval bila keduanya ada; tanpa Panjang Interval memakai aturan KKM lama; tanpa KKM memakai fallback 90/80/70. Pembulatan dan inklusivitas batas mengikuti §7. |
| BR-10 | KKM dan Panjang Interval adalah nilai per mapel/kelas, bukan per siswa. Pada mode KKM nilainya dapat diisi guru; mode lain memakai default mapel. |
| BR-11 | Bila skala berubah, seluruh siswa aktif pada mapel/kelas wajib dikirim dalam penyimpanan agar KKM/Panjang Interval tidak tercampur. |
| BR-12 | Entries tanpa siswa yang berubah tidak boleh mengubah nilainya; pengosongan nilai/deskripsi dikirim sebagai null dan dapat menghapus baris mapel sesuai aturan backend. |
| BR-13 | `entries` minimal 1 dan maksimal 500; student harus aktif dan berada di rombel terpilih. |
| BR-14 | Rapor `FINAL` menolak simpan nilai/rekap dengan 409; mobile harus refetch dan masuk mode read-only. |
| BR-15 | Scope selalu divalidasi server; filter client bukan kontrol keamanan. |
| BR-16 | Semester Ganjil/Genap independen; pindah semester memuat data baru. |
| BR-17 | Tidak ada antrean simpan offline. Saat offline, simpan dan Review PDF nonaktif. |
| BR-18 | Token dan data nilai/catatan/PDF tidak boleh masuk log atau analytics. |
| BR-19 | Rekap wali kelas hanya untuk rombel yang `homeroom_teacher_id`-nya user; endpoint rekap menolak non-wali dengan 403. |
| BR-20 | Sakit/Izin/Alpa adalah rekap manual 0–365 dan tidak otomatis dihitung dari sesi absensi. |
| BR-21 | Kepribadian hanya `Sangat Baik`, `Baik`, `Cukup`, `Kurang`; nilai lama yang tidak dikenal boleh dipertahankan sampai diganti. |
| BR-22 | Siswa dengan rapor `FINAL` atau `rombel_conflict` terkunci untuk rekap; rapor final tetap dapat direview bila tidak ada konflik. |
| BR-23 | PDF Rapor hanya boleh diakses wali kelas untuk siswa di kelasnya (atau Admin di web). Guru mapel yang mengajar di kelas yang sama mendapat 403. |
| BR-24 | PDF diunduh dengan header Authorization, ditampilkan dari cache privat aplikasi, lalu dihapus saat ditutup/logout. Tidak ada URL publik berisi token. |
| BR-25 | Review Rapor memakai PDF yang sudah ada; mobile tidak mengubah isi, tata letak, atau status rapor. |
| BR-26 | Bila satu siswa di sebuah mapel/kelas berstatus `FINAL`, layar Input Nilai untuk kelas/mapel tersebut dibuat read-only pada fase ini. |
| BR-27 | Mobile tidak boleh menampilkan atau memanggil endpoint Admin untuk memenuhi fitur guru. |
| BR-28 | Perubahan skala memengaruhi predikat semua siswa; setelah simpan, predikat yang ditampilkan harus berasal dari server. |

---

## 12. Kontrak API

Base URL mobile: `<server>/api/v1`. Semua endpoint membutuhkan `Authorization: Bearer <access_token>`. Kontrak detail ada di [Spesifikasi API](fastapi_endpoints_specification.md); ringkasan yang dipakai mobile:

### 12.1 Ringkasan endpoint

| Area | Method & path | Dipakai untuk |
| --- | --- | --- |
| Context guru | `GET /erapor/context` | Scope, role, tahun, rombel, mode, metadata aturan |
| Mapel | `GET /erapor/subjects` | Pilihan mapel dan default KKM/Panjang Interval |
| Nilai | `GET /erapor/grades` | Matriks siswa, KKM, Panjang Interval, predikat |
| Simpan nilai | `PUT /erapor/grades` | Simpan nilai/deskripsi/skala |
| Overview | `GET /erapor/overview` | Ringkasan progress kelas |
| Context wali | `GET /erapor/homeroom/context` | Tahun dan kelas wali |
| Siswa wali | `GET /erapor/homeroom/students` | Daftar siswa + rekap + status |
| Simpan rekap | `PUT /erapor/homeroom/students/{student_id}` | Simpan rekap satu siswa |
| PDF rapor | `GET /erapor/cards/{student_id}/pdf` | Review Rapor (wali kelas) |

### 12.2 `GET /erapor/context`

Response memuat `role`, flag peran, `grading_mode`, tahun ajaran, rombel, nama mapel, dan `predicate_rule`:

```json
{
  "role": "GURU",
  "is_homeroom_teacher": true,
  "is_subject_teacher": true,
  "subject_names": ["Matematika"],
  "grading_mode": "KKM",
  "academic_years": [
    { "id": "…", "year_name": "2099/2100", "is_active": true }
  ],
  "rombels": [
    {
      "id": "…",
      "name": "Kelas 7B",
      "class_level": null,
      "academic_year_id": "…",
      "is_homeroom": true
    }
  ],
  "predicate_rule": {
    "type": "KKM_OFFSET",
    "a_offset": 10,
    "b_offset": 0,
    "c_offset": -10,
    "fallback": [
      { "min": 90, "label": "A" },
      { "min": 80, "label": "B" },
      { "min": 70, "label": "C" },
      { "min": 0, "label": "D" }
    ],
    "interval_rule": {
      "type": "KKM_INTERVAL",
      "rounding": "INTEGER_HALF_UP"
    }
  }
}
```

- `interval_rule` wajib dipakai untuk legenda aturan baru; field offset/fallback lama tetap ada untuk aturan lama.
- Jangan memakai endpoint manajemen Admin untuk melengkapi tahun/rombel.

### 12.3 `GET /erapor/subjects`

Query: `academic_year_id`, `rombel_id`, `semester`.

Response array berisi field berikut:

```json
{
  "id": "…",
  "code": "MTK",
  "name": "Matematika",
  "category": "WAJIB",
  "sort_order": 1,
  "default_kkm": 70,
  "default_interval_length": 13.3,
  "is_active": true,
  "in_schedule": true,
  "has_grades": true
}
```

- `default_interval_length` dapat `null`.
- Array kosong → empty state mapel.

### 12.4 `GET /erapor/grades`

Query: `academic_year_id`, `semester`, `rombel_id`, `subject_id`.

```json
{
  "academic_year_id": "…",
  "semester": "GANJIL",
  "rombel_id": "…",
  "subject_id": "…",
  "subject_name": "Matematika",
  "kkm": 60,
  "interval_length": 13.3,
  "students": [
    {
      "student_id": "…",
      "full_name": "Ani",
      "nisn": "123…",
      "card_id": "…",
      "status": "DRAFT",
      "knowledge_score": null,
      "skills_score": null,
      "final_score": 73,
      "predicate": "C",
      "description": "Baik"
    }
  ]
}
```

- `status` bisa `null`, `DRAFT`, atau `FINAL`.
- `kkm`/`interval_length` dapat `null`; gunakan default mapel untuk legenda.
- Predikat adalah hasil server.

### 12.5 `PUT /erapor/grades`

```json
{
  "academic_year_id": "…",
  "semester": "GANJIL",
  "rombel_id": "…",
  "subject_id": "…",
  "kkm": 60,
  "interval_length": 13.3,
  "entries": [
    {
      "student_id": "…",
      "final_score": 73,
      "description": "Baik"
    }
  ]
}
```

- `kkm` dan `interval_length` hanya relevan untuk mode KKM; boleh diisi `null` agar server memakai default mapel. Untuk mode lain, jangan kirim override skala.
- K13 memakai `knowledge_score`/`skills_score`; Merdeka/KKM memakai `final_score`.
- `description` maksimal 1.000 karakter.
- Jika skala berubah, kirim semua siswa aktif; jika hanya nilai/deskripsi berubah, kirim baris yang berubah. Jangan pernah mengirim siswa di luar rombel.
- Respons `200`: `saved_count`, `cleared_count`, `cards_created`, `items`.
- Setelah sukses, refetch `grades` dan `overview`.

### 12.6 `GET /erapor/homeroom/context`

Tanpa query. Untuk Guru, daftar rombel sudah difilter ke kelas wali miliknya (Admin melihat semua di web, tetapi mobile Admin bukan target).

```json
{
  "academic_years": [
    { "id": "…", "year_name": "2099/2100", "is_active": true }
  ],
  "rombels": [
    {
      "id": "…",
      "name": "Kelas 7E",
      "class_level": "VII (Tujuh)",
      "academic_year_id": "…"
    }
  ]
}
```

### 12.7 `GET /erapor/homeroom/students`

Query wajib: `academic_year_id`, `semester`, `rombel_id`.

```json
[
  {
    "student_id": "…",
    "full_name": "Ani",
    "nisn": "123…",
    "card_id": "…",
    "status": "DRAFT",
    "rombel_conflict": false,
    "sick_days": 3,
    "permission_days": 1,
    "absent_days": 0,
    "behavior_score": "Sangat Baik",
    "diligence_score": "Baik",
    "neatness_score": "Cukup",
    "homeroom_notes": "Rajin di kelas.",
    "updated_at": "2026-12-15T08:00:00Z"
  }
]
```

- `card_id` null berarti rapor belum dibuat; `status` null.
- `status` dapat `DRAFT`, `FINAL`, atau `null`.
- `rombel_conflict` true berarti rapor tercatat di rombel lain.
- Untuk akun Guru, endpoint hanya untuk wali kelas kelas tersebut; selain itu 403. Admin tetap dapat mengaksesnya lewat web, tetapi mobile Admin bukan target.

### 12.8 `PUT /erapor/homeroom/students/{student_id}`

Body (semua field rekap dikirim, bukan partial patch):

```json
{
  "academic_year_id": "…",
  "semester": "GANJIL",
  "rombel_id": "…",
  "sick_days": 3,
  "permission_days": 1,
  "absent_days": 0,
  "behavior_score": "Sangat Baik",
  "diligence_score": "Baik",
  "neatness_score": "Cukup",
  "homeroom_notes": "Rajin di kelas."
}
```

Aturan:

- Sakit/Izin/Alpa bilangan bulat 0–365.
- Kepribadian null atau salah satu dari `Sangat Baik`, `Baik`, `Cukup`, `Kurang`, atau nilai lama yang persis sama dengan nilai tersimpan.
- Catatan maksimal 2.000 karakter.
- Sukses 200 mengembalikan data siswa terbaru; rapor dibuat otomatis bila belum ada.
- 403 bukan wali kelas (Admin tetap dapat memakai web); 409 rapor final atau konflik rombel; 422 siswa tidak aktif/bukan anggota kelas atau validasi field.

### 12.9 `GET /erapor/cards/{student_id}/pdf`

Query: `academic_year_id`, `semester`. Respons `200` berupa `application/pdf`.

- Hanya wali kelas siswa tersebut (atau Admin di web) yang boleh mengakses. Guru mapel biasa mendapat 403.
- 404 jika rapor belum dibuat.
- Panggil dengan header Authorization; jangan membuka URL langsung di browser eksternal tanpa mekanisme aman.
- PDF yang dihasilkan memakai data rapor saat ini; untuk rapor FINAL isinya adalah snapshot final.

### 12.10 Error map utama

| Status | Situasi | Penanganan mobile |
| --- | --- | --- |
| 401 | Token invalid/kedaluwarsa | Logout/login existing |
| 403 | Scope kelas/mapel/wali tidak valid | Pesan akses, refresh scope, kembali ke pilihan valid |
| 403 | Endpoint PDF dipanggil non-wali | Sembunyikan aksi Review; jangan retry otomatis |
| 404 | Tahun/rombel/mapel/siswa/rapor tidak ada | Pesan + refresh konteks |
| 409 | Rapor final, konflik rombel, siswa tidak sesuai | Refetch; kunci layar; tampilkan alasan |
| 422 | Validasi nilai/KKM/Panjang Interval/rekap | Tampilkan error field; jangan hapus input |
| 5xx/offline | Gangguan server/jaringan | Banner error; data lokal dipertahankan; retry manual |

### 12.11 Endpoint yang terbatas untuk Admin/web

Mobile Guru tidak boleh memakai:

| Endpoint | Alasan |
| --- | --- |
| `GET /erapor/profile` | Admin-only; mobile memakai metadata dari context |
| `GET/PUT /erapor/paper-settings`, `/erapor/settings*` | Pengaturan Admin |
| `GET /erapor/cards`, `GET /erapor/cards/{student_id}` (detail/editor) | Editor/daftar Admin |
| `PUT/DELETE /erapor/cards/{student_id}` | Edit rapor Admin/ekstrakurikuler |
| `POST /erapor/cards/{student_id}/finalize`, `/reopen` | Finalisasi Admin |
| `POST /erapor/cards/finalize-bulk` | Finalisasi massal per rombel Admin |
| `POST /erapor/batch-pdf` | Batch PDF Admin |
| `/management/*` | Master data Admin |

`GET /erapor/cards/{student_id}/pdf` adalah pengecualian yang diizinkan **hanya** dari alur Review Rapor wali kelas sesuai §12.9.

---

## 13. Model Data Mobile

```ts
export type Semester = "GANJIL" | "GENAP";
export type GradingMode = "K13" | "MERDEKA" | "KKM";
export type PersonalityRating = "Sangat Baik" | "Baik" | "Cukup" | "Kurang";

export type PredicateIntervalRule = {
  type: string;
  rounding: string;
};

export type PredicateRule = {
  type: string;
  a_offset: number;
  b_offset: number;
  c_offset: number;
  fallback: { min: number; label: string }[];
  interval_rule?: PredicateIntervalRule | null;
};

export type ERaporContext = {
  role: "ADMIN" | "GURU";
  teacher_id: string | null;
  is_homeroom_teacher: boolean;
  is_subject_teacher: boolean;
  subject_names: string[];
  grading_mode: GradingMode;
  predicate_rule: PredicateRule;
  academic_years: { id: string; year_name: string; is_active: boolean }[];
  rombels: {
    id: string;
    name: string;
    class_level: string | null;
    academic_year_id: string | null;
    is_homeroom: boolean;
  }[];
};

export type ERaporSubject = {
  id: string;
  code: string;
  name: string;
  category: string;
  sort_order: number;
  default_kkm: number | null;
  default_interval_length: number | null;
  is_active: boolean;
  in_schedule: boolean;
  has_grades: boolean;
};

export type ERaporGradeMatrix = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  subject_name: string;
  kkm: number | null;
  interval_length: number | null;
  students: {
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
  }[];
};

export type SaveGradesInput = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  subject_id: string;
  kkm?: number | null;
  interval_length?: number | null;
  entries: {
    student_id: string;
    knowledge_score?: number | null;
    skills_score?: number | null;
    final_score?: number | null;
    description?: string | null;
  }[];
};

export type ERaporHomeroomContext = {
  academic_years: { id: string; year_name: string; is_active: boolean }[];
  rombels: {
    id: string;
    name: string;
    class_level: string | null;
    academic_year_id: string;
  }[];
};

export type ERaporHomeroomStudent = {
  student_id: string;
  full_name: string;
  nisn: string | null;
  card_id: string | null;
  status: "DRAFT" | "FINAL" | null;
  rombel_conflict: boolean;
  sick_days: number;
  permission_days: number;
  absent_days: number;
  behavior_score: string | null;
  diligence_score: string | null;
  neatness_score: string | null;
  homeroom_notes: string | null;
  updated_at: string | null;
};

export type SaveHomeroomRecapInput = {
  academic_year_id: string;
  semester: Semester;
  rombel_id: string;
  sick_days: number;
  permission_days: number;
  absent_days: number;
  behavior_score: string | null;
  diligence_score: string | null;
  neatness_score: string | null;
  homeroom_notes: string | null;
};
```

---

## 14. State, Cache & Offline

Query key yang disarankan (React Query atau padanan):

```ts
["erapor", "context"]
["erapor", "subjects", yearId, rombelId, semester]
["erapor", "grades", yearId, semester, rombelId, subjectId]
["erapor", "overview", yearId, semester, rombelId]
["erapor", "homeroom", "context"]
["erapor", "homeroom", "students", yearId, semester, rombelId]
```

Aturan:

- Context disimpan singkat; refresh saat fokus dan pull-to-refresh.
- Setelah simpan nilai sukses: invalidate grades dan overview untuk konteks terkait.
- Setelah simpan rekap sukses: invalidate daftar siswa untuk tahun/semester/rombel/kelas terkait.
- Perubahan skala KKM/Panjang Interval dianggap dirty dan memicu pengiriman semua siswa aktif saat simpan.
- Draft lokal hanya di memori sampai simpan sukses; konfirmasi saat meninggalkan layar/berganti konteks.
- Jangan menyimpan token di penyimpanan biasa; gunakan secure storage existing.
- Cache PDF hanya file sementara di direktori privat aplikasi. Hapus saat viewer ditutup dan saat logout.
- Tidak ada antrean simpan offline. Saat offline, data yang sudah dimuat boleh dibaca, tetapi simpan dan Review PDF nonaktif.
- Saat pengguna berganti kelas/semester/tahun, batalkan query lama bila perlu dan jangan menampilkan data konteks lama sebagai hasil baru.
- Setelah logout, bersihkan cache nilai, rekap, dan file PDF.

---

## 15. Analytics & KPI

### 15.1 Event

| Event | Properti | Catatan |
| --- | --- | --- |
| `erapor_open` | `role`, `is_homeroom`, `is_subject` | Layar E-Rapor dibuka |
| `erapor_grades_loaded` | `student_count`, `final_count`, `mode` | Tanpa nama/nilai |
| `erapor_scale_changed` | `mode`, `has_interval`, `has_kkm` | Tanpa angka skala |
| `erapor_interval_legend_viewed` | `mode`, `rule` (`interval`/`legacy`/`fallback`) | Tanpa nilai |
| `erapor_save_attempt` | `dirty_count`, `scale_dirty`, `mode` | — |
| `erapor_save_success` | `saved_count`, `cleared_count`, `cards_created` | — |
| `erapor_save_error` | `status` | Tanpa nilai/deskripsi |
| `erapor_homeroom_open` | `rombel_count` | — |
| `erapor_homeroom_student_saved` | `has_notes`, `has_personality` | Tanpa nama/catatan |
| `erapor_homeroom_save_error` | `status` | — |
| `erapor_report_preview_opened` | `status` | Jangan kirim nama/NISN |
| `erapor_report_preview_error` | `status` | — |
| `erapor_report_shared` | `status` | — |

### 15.2 KPI

- Persentase guru yang membuka Input Nilai minimal sekali seminggu.
- Persentase wali kelas yang mengisi rekap minimal satu siswa per minggu.
- Save success rate Input Nilai dan Rekap Wali Kelas ≥98% pada pilot.
- Jumlah error 403/409 per 100 simpan.
- Persentase wali kelas yang membuka Review Rapor minimal sekali.
- Waktu rata-rata dari membuka kelas sampai simpan rekap pertama.
- Tidak ada data loss draft dan tidak ada akses lintas kelas/PDF yang berhasil.

---

## 16. Test Plan

### 16.1 Unit test

- Parse/validasi KKM dan Panjang Interval (0–100, >0–100, maksimal dua desimal).
- Menyusun legenda aturan interval; parity dengan vektor uji backend: KKM 60/interval 13,3 → (73, 87); pembulatan .5; KKM desimal; batas yang tidak mungkin dicapai.
- Memilih aturan interval vs KKM lama vs fallback; aturan hanya aktif bila metadata `interval_rule` tersedia.
- Menentukan dirty state skala dan baris; payload semua siswa dikirim saat skala berubah.
- Validasi rekap: bilangan bulat 0–365, pilihan kepribadian, catatan 2.000 karakter, nilai lama.
- State kunci rapor final/konflik.
- Error mapping 401/403/404/409/422/offline.
- Siklus hidup PDF: unduhan dengan auth, file sementara, hapus saat tutup/logout.
- Menu/role: wali, guru mapel, gabungan; menu wali dan empty state.

### 16.2 Integration test (mock/MSW atau backend uji)

- `GET /erapor/context` sukses/kosong, termasuk metadata `predicate_rule.interval_rule`.
- `GET /erapor/grades` dengan KKM/Panjang Interval dan status campuran.
- `PUT /erapor/grades` sukses, final 409, validasi 422, jaringan gagal.
- Simpan nilai hanya baris dirty; simpan skala mengirim semua siswa.
- `GET /erapor/homeroom/context` dan `students`.
- `PUT /erapor/homeroom/students/{id}` sukses, 403, 409 final/konflik, 422.
- `GET /erapor/cards/{id}/pdf` dengan auth; 403 untuk guru mapel; 404 tanpa rapor.
- Tidak ada request ke endpoint Admin atau manajemen.

### 16.3 Device/E2E

Gunakan backend E2E terisolasi dengan fixture guru:

| Akun | Peran | Fixture |
| --- | --- | --- |
| `e2e-guru` | Wali Kelas + Guru Mapel | Kelas 7B; Matematika di beberapa kelas |
| `e2e-mapel` | Guru Mapel | IPA di 7C/7D |
| `e2e-wali` | Wali Kelas | Kelas 7E; hanya sebagai wali |

Kredensial hanya untuk backend E2E: `e2e-guru/e2e-guru-pass`, `e2e-mapel/e2e-mapel-pass`, `e2e-wali/e2e-wali-pass`. Jangan dipakai di production.

Skenario wajib:

1. `e2e-wali`: buka Rekap Wali Kelas, pilih 7E, isi Sakit/Izin/Alpa, kepribadian, catatan, simpan; reload menampilkan data.
2. `e2e-wali`: buka Review Rapor untuk siswa yang memiliki rapor, PDF terpratinjau, tombol Bagikan PDF membuka share sheet; tidak ada nama/isi PDF di log.
3. `e2e-guru`: sebagai wali 7B dapat mengisi rekap dan review; sebagai guru mapel tetap hanya melihat mapel/kelas yang diizinkan.
4. `e2e-mapel`: Rekap Wali Kelas menampilkan empty state; tidak ada data kelas; API rekap mengembalikan 403.
5. Input Nilai mode KKM: isi KKM 60 dan Panjang Interval 13,3, legenda menampilkan D/C/B/A dengan batas 60/73/87; skor 73 menjadi C, 87 menjadi B, 87,01 menjadi A.
6. Input Nilai tanpa Panjang Interval memakai aturan KKM lama; tanpa KKM memakai fallback.
7. Validasi: Panjang Interval 0, >100, atau tiga desimal; tampilkan error dan nonaktifkan simpan; PI tanpa KKM menampilkan petunjuk.
8. Perubahan hanya skala mengirim seluruh siswa; setelah simpan, semua predikat berubah konsisten.
9. Rapor final: Input Nilai read-only dan simpan nonaktif; rekap siswa final read-only; PDF tetap dapat direview bila tidak ada konflik.
10. Rombel conflict: rekap terkunci dan Review disembunyikan; pesan sesuai.
11. Rincian kehadiran/kepribadian/catatan tetap ada setelah error jaringan; konfirmasi saat back.
12. Offline: banner, simpan/Review PDF nonaktif, data lokal tidak hilang.
13. 401: token kedaluwarsa → login; 403: scope berubah → kembali ke pilihan valid.
14. Tombol/input memenuhi target sentuh 44 px dan label aksesibilitas; uji Android kecil, iPhone kecil, font besar, mode gelap, keyboard terbuka.
15. Tidak ada aksi finalisasi/reopen/pengaturan kertas/batch PDF/master data di mobile.

### 16.4 Manual QA

- Dua akun guru berbeda pada satu perangkat (logout/login).
- Dua sesi mengedit siswa yang sama; perilaku last-write-wins dipahami dan data terbaru tampil setelah refetch.
- PDF besar/lambat unduh; tutup di tengah unduhan.
- Kelas dengan banyak siswa (minimal 30) dan daftar rekap.
- Rotasi perangkat dan orientasi PDF.
- Aplikasi di background saat form dirty.

---

## 17. Acceptance Criteria

- [ ] Menu Input Nilai dan Rekap Wali Kelas tersedia untuk Guru; Admin tidak melihat modul ini.
- [ ] Wali kelas dapat mengisi semua mapel di kelasnya; guru mapel hanya mapel/kelas yang diizinkan server.
- [ ] Peran gabungan berjalan tanpa toggle.
- [ ] Mode KKM menampilkan KKM dan Panjang Interval; mode K13/Merdeka memakai default mapel/fallback.
- [ ] Legenda interval A–D muncul di layar Input Nilai dan mengikuti aturan KKM + Panjang Interval, termasuk pembulatan dan batas.
- [ ] Legenda sama dengan predikat server; mobile tidak menyimpan predikat hasil hitungan klien.
- [ ] Perubahan KKM/Panjang Interval mengirim seluruh siswa aktif dan menghasilkan predikat yang konsisten.
- [ ] Nilai 0–100/2 desimal, deskripsi ≤1.000 karakter, dan skala tervalidasi; error 422 ditampilkan.
- [ ] Rapor final membuat Input Nilai read-only; percobaan simpan ditolak dengan pesan yang jelas.
- [ ] Rekap wali kelas dapat diisi, disimpan, dan dimuat ulang; rapor dibuat otomatis bila belum ada.
- [ ] Siswa final/konflik terkunci; tombol Review hanya muncul untuk siswa dengan rapor dan tanpa konflik.
- [ ] PDF rapor dapat dipratinjau dan dibagikan lewat mobile; PDF tidak dapat diakses guru mapel biasa.
- [ ] File PDF sementara dihapus saat ditutup/logout; tidak ada token di URL.
- [ ] Offline tidak menghilangkan perubahan lokal; simpan/Review PDF nonaktif.
- [ ] Scope kosong, tidak ada siswa, dan tidak ada kelas wali menampilkan empty state yang jelas.
- [ ] Tidak ada aksi finalisasi, reopen, pengaturan kertas, batch PDF, ekstrakurikuler, atau master data di mobile.
- [ ] Tampilan mobile memenuhi target sentuh 44 px, label aksesibilitas, dan tidak mengandalkan warna saja.
- [ ] Analytics tidak memuat nama siswa, NISN, nilai, catatan, atau isi PDF.
- [ ] Unit, integration, dan device E2E lulus.

---

## 18. Rencana Rilis & Rollout

| Tahap | Aktivitas | Gate |
| --- | --- | --- |
| 1. Development | Layar Input Nilai dengan skala interval; layar Rekap; PDF viewer; API client | Unit + integration tests lulus |
| 2. Internal QA | Device matrix, validasi KKM/PI, final lock, PDF, offline | Semua skenario §16.3 lulus |
| 3. Pilot | 3–5 guru (wali, mapel, gabungan) | Save success ≥98%; tidak ada akses lintas peran; PDF berfungsi |
| 4. Rollout | Semua guru | Feature flag aktif dan monitoring error |

Feature flag yang disarankan:

- `erapor_mobile_enabled`: modul e-Rapor dasar (dari v1).
- `erapor_homeroom_mobile_enabled`: Rekap Wali Kelas dan Review PDF.
- `erapor_interval_mobile_enabled`: input KKM/Panjang Interval dan legenda baru.

Bila flag mati, menu terkait tidak tampil; deep link diarahkan ke home. Jika hanya flag interval yang mati, mobile memakai aturan KKM lama/fallback dan tidak menampilkan field baru.

---

## 19. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Legenda mobile berbeda dengan predikat server | Guru memilih nilai dengan harapan predikat salah | Pakai metadata server, vektor uji parity, dan predikat hanya dari server |
| Perubahan skala hanya tersimpan di sebagian siswa | KKM/Panjang Interval berbeda antar baris | Kirim semua siswa aktif saat skala berubah; uji regression |
| Rapor final teredit | Save 409 berulang | Deteksi final, read-only, banner; refetch |
| Guru mapel melihat rekap/PDF | Pelanggaran privasi data siswa | Backend 403, tombol hanya di Rekap Wali, uji akses |
| Token/PDF terekspos | Kebocoran data | Unduhan dengan header Authorization, cache privat, hapus file, no log |
| File PDF tertinggal di perangkat | Data siswa tersimpan tanpa izin | Hapus saat tutup/logout; jangan simpan permanen tanpa aksi pengguna |
| Dua perangkat mengedit siswa sama | Catatan/angka tertimpa | Refetch saat fokus, tidak ada offline write, konfirmasi dan komunikasi last-write-wins |
| Guru mengira Sakit/Izin/Alpa otomatis | Data tidak cocok dengan absensi harian | Label input manual dan bantuan kontekstual; jangan sinkronkan diam-diam |
| Jaringan buruk saat simpan | Data hilang | Simpan draft di memori, jangan reset saat error, retry manual |
| Daftar siswa/PDF besar | UI tersendat | Virtualisasi, spinner, batalkan unduhan, retry |
| Peran gabungan membingungkan | Salah pilih kelas/mapel | Badge peran, label kelas wali, scope server, header konteks jelas |
| Perubahan aturan interval di masa depan | Mobile dan web tidak sinkron | Metadata aturan dan kontrak API sebagai sumber; uji parity di kedua platform |

---

## 20. Dependensi & Keputusan

### 20.1 Dependensi

- Backend sudah menyediakan endpoint guru, rekap wali kelas, PDF, dan metadata aturan interval. Migrasi yang wajib sudah berjalan sampai `0022_interval_length`.
- Auth mobile existing (bearer token).
- API client, komponen form/list, secure storage, dan mekanisme share PDF existing/ditambahkan di aplikasi mobile.
- Fixture E2E guru di backend sudah tersedia.
- Admin tetap menggunakan web untuk finalisasi, pengaturan, dan data induk.

### 20.2 Keputusan

1. Mobile hanya untuk role **Guru**; Admin tetap web.
2. **Rekap Wali Kelas dan Review/PDF Rapor** masuk ruang lingkup mobile v2; pembatasan v1 yang menyatakan keduanya hanya web dicabut.
3. **Finalisasi, reopen, pengaturan kertas, batch PDF, ekstrakurikuler, master data** tetap web.
4. **KKM + Panjang Interval** menjadi aturan predikat baru bila keduanya tersedia; tanpa Panjang Interval tetap aturan lama; tanpa KKM tetap fallback.
5. Mobile boleh menyusun legenda dari metadata, tetapi predikat final selalu dari server.
6. KKM dan Panjang Interval adalah nilai per mapel/kelas, bukan per siswa; perubahan skala mengirim seluruh siswa.
7. Bila ada siswa final pada mapel/kelas, Input Nilai mobile read-only.
8. Sakit/Izin/Alpa adalah rekap manual; tidak ada sinkronisasi absensi otomatis pada fase ini.
9. Review PDF memakai unduhan terautentikasi dan share sheet; tidak ada URL publik dan tidak ada PDF viewer berbasis iframe web.
10. Tidak ada antrean simpan offline.
11. Tidak ada endpoint atau migrasi baru khusus untuk mobile; perubahan skema interval sudah tersedia di backend.

---

## 21. Lampiran — Urutan Request

### 21.1 Input Nilai dengan skala interval

```mermaid
sequenceDiagram
    autonumber
    participant G as Guru (Mobile)
    participant API as FastAPI
    G->>API: GET /erapor/context
    API-->>G: scope, mode, predicate_rule
    G->>API: GET /erapor/subjects
    API-->>G: mapel, default_kkm, default_interval_length
    G->>API: GET /erapor/grades
    API-->>G: siswa, kkm, interval_length, predikat
    G->>API: PUT /erapor/grades {kkm, interval_length, entries}
    API-->>G: saved_count, cleared_count
    G->>API: GET /erapor/grades (refresh)
    API-->>G: predikat terbaru
```

### 21.2 Rekap Wali Kelas dan Review Rapor

```mermaid
sequenceDiagram
    autonumber
    participant G as Wali Kelas (Mobile)
    participant API as FastAPI
    G->>API: GET /erapor/homeroom/context
    API-->>G: academic_years, rombels (milik wali)
    G->>API: GET /erapor/homeroom/students?year&semester&rombel
    API-->>G: siswa, status, rekap
    G->>API: PUT /erapor/homeroom/students/{student_id}
    API-->>G: rekap terbaru
    G->>API: GET /erapor/cards/{student_id}/pdf?year&semester
    API-->>G: application/pdf (terautentikasi)
    G->>G: simpan sementara, tampilkan viewer, bagikan
```

---

## 22. Definition of Done

- Semua FR prioritas M terimplementasi.
- Semua acceptance criteria §17 terpenuhi.
- Unit, integration, dan device E2E lulus, termasuk skenario final/konflik/PDF.
- Tidak ada akses endpoint Admin atau data lintas kelas dari layar Guru.
- Analytics bebas data pribadi, nilai, catatan, dan isi PDF.
- File PDF sementara dibersihkan saat tutup/logout.
- Dokumentasi API/client dan panduan pengguna mobile diperbarui.
- Feature flag, rencana rollback, dan demo ke Product Owner/wali kelas disetujui.

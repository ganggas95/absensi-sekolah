# Penilaian Terpadu: Materi, Nilai Harian, Mid/UAS, dan Komposisi Nilai

Fitur ini menambahkan catatan materi dan nilai selama KBM, komponen Mid Semester dan Ujian Semester, komposisi Nilai Semester, serta dasbor akademik. Sumber kebenaran nilai adalah komponen, bukan nilai akhir yang diketik langsung.

## 1. Alur data

| Data | Tempat input | Keterangan |
|---|---|---|
| Pembahasan/Materi | Tab sesi absensi | Teks per sesi; dapat diubah hanya saat sesi terbuka |
| Nilai Harian Pengetahuan/Keterampilan | Tab **Nilai Harian** sesi | Opsional per siswa dan per pertemuan; kosong berbeda dari 0 |
| Nilai Mid Semester | **Nilai Ujian → Mid Semester** | Pengetahuan/Keterampilan; tidak memiliki cetak/PDF |
| Nilai Ujian Semester | **Nilai Ujian → Ujian Semester** | Pengetahuan/Keterampilan |
| Nilai Absensi | Dihitung sistem | Absensi KBM mata pelajaran dalam tanggal semester |

Nilai harian disimpan per sesi. Rata-rata dihitung dari seluruh pertemuan yang memiliki nilai dalam periode semester untuk mapel dan siswa tersebut. Nilai kosong tidak diisi nol.

## 2. Periode semester

Admin mengatur tanggal mulai/selesai setiap semester di **Komposisi Nilai**. Tanggal tidak boleh tumpang tindih dengan periode lain. Sesi KBM dan absensi di luar tanggal semester tidak dihitung ke komponen, tetapi datanya tidak dihapus. Komposisi nilai tidak aktif otomatis; selama belum aktif, input nilai manual lama tetap berlaku.

## 3. Komposisi nilai

Admin mencentang sumber nilai dan mengisi bobot. Bobot yang dicentang dinormalkan menjadi 100%. Minimal satu sumber akademik harus dipilih; absensi tidak dapat menjadi satu-satunya sumber.

Rumus per siswa, mapel, dan semester:

```text
Pengetahuan  = (wH × HP + wM × MP + wU × UP) / (wH + wM + wU)
Keterampilan = (wH × HK + wM × MK + wU × UK) / (wH + wM + wU)

Akademik      = rata-rata(Pengetahuan, Keterampilan)
Nilai Semester = (Wakademik × Akademik + wA × Absensi) / (Wakademik + wA)

Wakademik = wH + wM + wU
```

- `HP/HK`: rata-rata Nilai Harian Pengetahuan/Keterampilan.
- `MP/MK`: Nilai Mid Semester.
- `UP/UK`: Nilai Ujian Semester.
- `A`: Nilai Absensi.
- `wH/wM/wU/wA`: bobot Harian, Mid, UAS, dan Absensi.

Absensi memengaruhi Nilai Semester, bukan Pengetahuan atau Keterampilan. Bila absensi tidak dicentang, `wA = 0` dan Nilai Semester sama dengan Akademik.

Contoh: bobot 30:20:40:10 menghasilkan Pengetahuan/Keterampilan dari 30:20:40, lalu Nilai Semester 90% rata-rata keduanya ditambah 10% Nilai Absensi.

### Kelengkapan

Komponen yang dicentang wajib tersedia. Jika satu komponen belum ada, nilai akhir belum lengkap dan rapor tidak dapat difinalisasi. Sistem tidak menghapus komponen yang belum ada lalu menormalkan bobot per siswa. Nilai 0 adalah nilai sah.

Pembulatan dilakukan konsisten ke dua desimal (setengah ke atas). Predikat memakai aturan KKM yang sudah ada.

## 4. Nilai Absensi

Absensi yang dihitung hanya pertemuan KBM (bukan ujian/ekstrakurikuler) pada mapel tersebut dalam tanggal semester:

```text
Absensi = 100 × (HADIR + 0,5 × TERLAMBAT + IZIN + SAKIT)
              / (HADIR + TERLAMBAT + IZIN + SAKIT + ALPA)
```

Izin/sakit bernilai penuh, terlambat setengah, alpa nol. Tanpa catatan kehadiran, Nilai Absensi belum tersedia (bukan 100).

Status `BOLOS` tidak ditambahkan. Untuk dasbor, **indikasi bolos** berarti siswa tercatat ALPA pada suatu sesi KBM dan hadir/terlambat pada sesi lain di hari yang sama. **Hari alpha** berarti ada ALPA tanpa kehadiran/terlambat pada sesi lain hari itu. Kedua angka adalah indikasi dari data yang tercatat, bukan kesimpulan pasti.

## 5. Versi, finalisasi, dan kunci

Setiap penyimpanan komposisi membuat versi baru. Pengetahuan, Keterampilan, dan Nilai Semester dihitung server dari sumber mentah. Saat skema aktif:

- Input nilai akhir manual pada menu Input Nilai dinonaktifkan dan ditolak server.
- Finalisasi menyimpan snapshot komponen, bobot, versi, dan hasil ke baris rapor.
- Rapor FINAL tidak dihitung ulang ketika bobot berubah, absensi dikoreksi, atau nilai komponen berubah.
- Input Mid/UAS dan nilai harian untuk siswa dengan rapor FINAL terkunci.
- Sesi yang ditutup tidak dapat diubah sampai dibuka kembali pada hari yang sama
  melalui alur buka sesi yang ada. Koreksi pertemuan hari sebelumnya belum
  tersedia pada versi ini.

## 6. Dasbor Akademik

Menu **E-Rapor → Dasbor Akademik** menampilkan, untuk periode dan filter kelas/mapel:

- **Ringkasan Ujian Semester**: kelengkapan UAS, rata-rata Pengetahuan/Keterampilan, jumlah siswa di bawah KKM, per kelas dan mapel.
- **Capaian siswa**: rata-rata Pengetahuan/Keterampilan dari mapel yang nilainya lengkap. Ambang “baik” dan “perlu peningkatan” bersifat analitik dan dapat diatur; bukan pengganti KKM.
- **Kehadiran yang perlu perhatian**: hari alpha, sesi terlambat, dan indikasi bolos di atas ambang periode.

Ambang awal: baik ≥ 85, perlu peningkatan < 75, hari alpha 3, sesi terlambat 3, indikasi bolos 2. Admin dapat mengubahnya di halaman Komposisi Nilai. Bagian kehadiran hanya ditampilkan untuk admin dan wali kelas yang bersangkutan.

## 7. Hak akses

- Materi dan nilai harian: guru pemilik jadwal sesi atau admin.
- Mid/UAS: admin dan guru yang memenuhi scope mapel/kelas e-Rapor yang sudah ada.
- Periode dan komposisi: admin saja.
- Dasbor: admin seluruh sekolah; guru mengikuti kelas/mapel yang dapat diakses. Data kehadiran seluruh hari dibatasi untuk admin dan wali kelas.

## 8. Skema dan API

Migrasi `0025_grade_composition` menambahkan:

- `academic_terms` — tanggal semester.
- `assessment_schemes` — versi komposisi, bobot, dan ambang dasbor.
- `assessment_scores` — nilai Mid/UAS per siswa, mapel, periode, komponen.
- `session_daily_grades` — nilai harian unik per sesi dan siswa.
- Kolom materi pada `attendance_sessions`.
- Snapshot `assessment_scheme_id` dan `grade_breakdown` pada `report_card_subjects`.

Endpoint utama:

- `PUT /attendance/daily/sessions/{id}/material`
- `GET/PUT /attendance/daily/sessions/{id}/grades`
- `GET/PUT /erapor/terms`
- `GET/POST /erapor/assessment-schemes`
- `GET/PUT /erapor/exam-grades`
- `GET /erapor/dashboard/academic`

Rincian kontrak ada di [spesifikasi endpoint](fastapi_endpoints_specification.md), sedangkan tabel dan relasi ada di [skema arsitektur](architecture_and_database_schema.md).

## 9. Transisi nilai manual dan batasan versi ini

Saat komposisi pertama kali diaktifkan pada semester yang sudah memiliki nilai
manual DRAFT, pratinjau menunjukkan jumlah mapel yang berubah dan belum lengkap.
Nilai manual yang diganti tetap disimpan di `grade_breakdown.legacy_manual`
(pengetahuan, keterampilan, nilai akhir, predikat, dan deskripsi) sebagai jejak
audit. Nilai tersebut bukan komponen aktif dan tidak dipakai menghitung ulang.
Rapor FINAL tidak disentuh.

Belum termasuk: cetak Mid Semester, lampiran materi, impor Excel, bobot per
tugas, kustomisasi rumus absensi bebas, dan label siswa “malas”. Rapor final
yang dibuka kembali memakai data saat perhitungan berikutnya sampai ada
mekanisme hitung ulang manual khusus; versi finalnya sendiri tetap tidak
berubah. Koreksi materi atau nilai harian untuk sesi dari hari sebelumnya belum
memiliki jalur buka-kembali; sesi tersebut hanya dapat dibaca. Mata pelajaran
yang diwajibkan masih diturunkan dari jadwal KBM satu tahun ajaran, belum
dipisahkan per semester.

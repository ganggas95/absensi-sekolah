# PRD — Absensi Wajah Kelas untuk Aplikasi Mobile Guru

| Field | Nilai |
| --- | --- |
| Nama dokumen | PRD Absensi Wajah Kelas — Mobile Guru |
| Versi | 1.0 (Draft) |
| Tanggal | 23 November 2026 |
| Status | Draft untuk review |
| Pemilik | Tim Produk Absensi SMPI Bina Cendekia Aqwam |
| Platform | Android & iOS — React Native / Expo |
| Target rilis | Rilis aplikasi mobile berikutnya |
| Prasyarat backend | Face scan & record bulk (sudah tersedia), migration `0011_sface_128` |
| Dokumen terkait | [Face Attendance](face-attendance.md), [Spesifikasi API](fastapi_endpoints_specification.md), [Arsitektur & Skema DB](architecture_and_database_schema.md), [PRD Sesi Absensi Mobile](prd-buka-tutup-sesi-absensi-mobile.md) |

### Status implementasi per 23 November 2026

| Layer | Status |
| --- | --- |
| Model SFace/YuNet + quality gate + 128-d | **Selesai** |
| Endpoint scan sesi + record bulk | **Selesai** |
| Halaman web satu mode **Absensi Wajah** | **Selesai** |
| Aplikasi mobile Guru | **Belum** — ruang lingkup PRD ini |
| Enrollment wajah | **Web Admin** — bukan fitur mobile |
| Liveness / anti-spoof | **Belum** — di luar fase ini |

---

## 1. Ringkasan Eksekutif

Guru membutuhkan cara cepat mencatat kehadiran kelas tanpa memanggil siswa satu per satu. Fitur web terbaru sudah menyediakan satu mode **Absensi Wajah**: guru membuka sesi KBM, mengarahkan kamera ke siswa, dan siswa yang dikenali otomatis masuk daftar hadir sementara. Data baru dikirim ke server setelah guru melakukan cross-check dan menekan **Kirim Absensi**.

PRD ini mendefinisikan fitur yang setara untuk aplikasi mobile Guru:

1. Satu tombol **Absensi Wajah** pada layar absensi/jadwal.
2. Layar kamera besar dengan overlay wajah dan daftar siswa yang terdeteksi.
3. Daftar hadir disimpan di state lokal sampai guru mengonfirmasi.
4. Guru dapat menggeser kamera beberapa kali; siswa yang sudah terdeteksi tetap tersimpan.
5. Cross-check sebelum submit; setelah sukses kembali ke layar absensi untuk menangani siswa terlambat.

Tujuan utamanya bukan “mengenali wajah secepat mungkin”, tetapi **mengurangi waktu mencatat kelas** dengan risiko salah catat yang dapat dikoreksi sebelum submit.

---

## 2. Latar Belakang & Masalah

### 2.1 Kondisi saat ini

- Web Admin/Guru sudah memiliki alur enrollment 1:1 dan halaman `/attendance/face` untuk absensi kelas.
- Mobile Guru saat ini fokus pada sesi absensi, QR/NISN, dan pencatatan manual.
- Guru yang memakai mobile harus mencatat satu per satu, memindai QR, atau mengetik NISN — lambat untuk kelas 30+ siswa.
- Kamera kelas menampilkan banyak wajah sekaligus; daftar siswa perlu diperbarui saat guru menggeser kamera, bukan hanya satu snapshot.

### 2.2 Masalah pengguna

| Masalah | Dampak |
| --- | --- |
| Pencatatan satu per satu memakan waktu | Awal pelajaran terganggu, guru cenderung menunda absensi |
| QR/NISN bergantung pada kartu/HP siswa | Siswa lupa kartu, kamera lambat, antrean |
| Foto grup yang tidak muat satu frame | Sebagian siswa tidak terdeteksi |
| Salah kenal wajah | Kehadiran salah harus dikoreksi manual setelah tersimpan |

### 2.3 Peluang

Server sudah dapat memproses banyak wajah per frame dan mengembalikan kandidat siswa. Mobile hanya perlu:

- menangkap frame kecil secara berkala,
- menampilkan hasil di kamera,
- mengakumulasi siswa yang cocok di state lokal,
- meminta konfirmasi guru sebelum menyimpan.

---

## 3. Tujuan & Non-Tujuan

### 3.1 Tujuan

| ID | Tujuan | Ukuran keberhasilan |
| --- | --- | --- |
| G-01 | Satu pintu masuk absensi wajah di mobile | 100% guru memakai tombol **Absensi Wajah**; tidak ada dua mode terpisah |
| G-02 | Guru dapat mencatat kelas dengan beberapa sapuan kamera | Rata-rata < 5 menit untuk 30 siswa pada perangkat uji |
| G-03 | Tidak ada data tersimpan sebelum konfirmasi | 0 record tercipta sebelum **Kirim Absensi** |
| G-04 | Guru dapat mengoreksi hasil sebelum submit | Daftar dapat dihapus/ditinjau di modal cross-check |
| G-05 | Setelah submit kembali ke absensi | Guru dapat mencatat siswa terlambat lewat QR/NISN/manual |
| G-06 | Foto tidak disimpan | 0 file foto wajah di server/device setelah request |
| G-07 | Aman dan sesuai hak akses | Hanya guru jadwal tersebut/admin yang dapat scan/submit |

### 3.2 Non-tujuan (fase ini)

- Enrollment wajah di mobile (tetap di web Admin, 1:1).
- Absensi ujian/EXAM.
- Absensi guru (datang/pulang).
- On-device face recognition/embedding (SFace tetap di server).
- Liveness, anti-spoof, deteksi topeng/photo replay.
- Mode offline penuh/antrean submit otomatis.
- 30 FPS atau streaming video realtime.
- Perubahan schema database atau enrollment template.
- Notifikasi push.
- Penggantian halaman tes wajah Admin.

---

## 4. Pengguna & Peran

| Persona | Kebutuhan | Hak akses |
| --- | --- | --- |
| **Guru pengampu** | Membuka sesi, memindai kelas, cross-check, submit, kembali | Hanya jadwal miliknya |
| **Admin** | Menggantikan/membantu guru saat uji atau pertukaran jadwal | Semua jadwal (mobile admin bukan target utama) |
| **Siswa** | Wajah terdeteksi dan tercatat hadir | Tidak berinteraksi dengan aplikasi |

Asumsi: satu guru dapat mengajar beberapa jadwal/rombel pada hari yang sama. Setiap jadwal memiliki sesi absensi terpisah.

---

## 5. Ruang Lingkup

### 5.1 In scope

1. Satu tombol **Absensi Wajah** pada layar absensi/jadwal mobile.
2. Layar baru `FaceAttendanceScreen` dengan judul mapel–rombel, sesi aktif, kamera, overlay, daftar hadir state, modal cross-check, submit, dan navigasi kembali.
3. Hook kamera/scan yang mengirim frame kecil ke endpoint scan sesi.
4. Akumulasi hasil per siswa; dedupe; koreksi/hapus; penanda sudah tercatat.
5. Integrasi API `POST /attendance/face/scan` dan `POST /attendance/face/record-bulk`.
6. Loading/error/permission/background handling.
7. Analytics, testing, dan rencana rilis.

### 5.2 Out of scope

- Perubahan backend di luar endpoint yang sudah ada (kecuali bug yang ditemukan saat integrasi).
- Enrollment/penghapusan template.
- Perubahan UI web.
- Deteksi/antispoof tingkat lanjut.
- Sinkronisasi offline.

---

## 6. Definisi & Istilah

| Istilah | Definisi |
| --- | --- |
| **Sesi absensi** | Konteks KBM untuk satu jadwal pada satu tanggal; harus terbuka. |
| **Frame scan** | JPEG kecil (±640 px) yang dikirim ke server untuk deteksi. |
| **Detected student** | Siswa dengan hasil `MATCHED` pada frame; disimpan di state lokal. |
| **Pending** | Siswa terdeteksi yang belum tercatat dan akan dikirim saat submit. |
| **Already recorded** | Siswa sudah memiliki record pada sesi; tidak dikirim ulang. |
| **Cross-check** | Modal guru memeriksa daftar sebelum submit. |
| **Scan interval** | Jarak antar-request frame; target 250–300 ms, satu request in-flight. |
| **Confidence/similarity** | Skor SFace 0–1; ditampilkan sebagai persentase. |
| **Mapel/Rombel** | Nama mata pelajaran dan kelompok belajar dari data jadwal. |

---

## 7. Alur Pengguna

### 7.1 Alur utama

```mermaid
flowchart TD
    A[Guru membuka jadwal/sesi di mobile] --> B[Tombol Absensi Wajah]
    B --> C[FaceAttendanceScreen]
    C --> D{Sesi terbuka?}
    D -->|Tidak| E[Pesan sesi tertutup + kembali]
    D -->|Ya| F[Kartu sesi + judul Mapel-Rombel]
    F --> G[Tap Aktifkan Kamera]
    G --> H[Scan loop 250-300ms]
    H --> I[Overlay wajah + label]
    I --> J{MATCHED?}
    J -->|Ya| K[Tambahkan/update daftar Hadir state]
    J -->|Tidak| L[Label Ambigu/Tidak dikenal/Kualitas]
    K --> M[Guru geser kamera; daftar bertambah]
    M --> N[Tap Submit Absensi]
    N --> O[Modal cross-check]
    O -->|Tutup| H
    O -->|Kirim Absensi| P[POST /attendance/face/record-bulk]
    P -->|Sukses| Q[Kembali ke layar absensi]
    P -->|Gagal| O
```

### 7.2 Alur membuka layar

1. Guru membuka jadwal KBM/sesi yang aktif.
2. Tap **Absensi Wajah**.
3. Aplikasi membawa `sessionId`, `scheduleId`, `scheduleTitle`, `rombelName/rombelNames`, dan `mapelName` (bila tersedia) dari layar sebelumnya.
4. Aplikasi memvalidasi sesi (`GET /attendance/daily/sessions?schedule_event_id=...`) dan memastikan `is_open`.
5. Jika sesi tidak ada/tertutup → tampilkan pesan dan tombol kembali; kamera tidak diaktifkan.

### 7.3 Alur scanning

1. Guru menekan **Aktifkan Kamera** (izin kamera diminta saat itu).
2. Kamera belakang aktif, preview full-frame.
3. Aplikasi menangkap frame setiap ±300 ms; hanya satu request in-flight.
4. Server mengembalikan wajah + kandidat.
5. Wajah `MATCHED` ditambahkan ke `Map<studentId, DetectedStudent>`; wajah lain hanya label.
6. Guru dapat menggeser kamera; daftar tidak hilang saat wajah keluar frame.
7. Guru dapat menghapus siswa dari daftar bila salah.

### 7.4 Alur submit

1. Guru menekan **Submit Absensi (N)**.
2. Modal cross-check menampilkan N siswa pending: nama, NISN, rombel, similarity.
3. **Tutup** → modal tertutup; daftar dan kamera tetap; scan dapat dilanjutkan.
4. **Kirim Absensi** → API record bulk; tombol disabled selama request.
5. Sukses → kembali ke layar absensi; data sesi di-refresh.
6. Gagal → modal tetap terbuka, pesan error; state tidak hilang.

---

## 8. Kebutuhan Fungsional

Prioritas: **M** = Must, **S** = Should, **C** = Could.

| ID | Prioritas | Kebutuhan |
| --- | --- | --- |
| FR-01 | M | Hanya satu tombol **Absensi Wajah** di layar absensi/jadwal. |
| FR-02 | M | Tombol membawa `sessionId` dan metadata mapel/rombel ke `FaceAttendanceScreen`. |
| FR-03 | M | Layar menampilkan judul **“Absensi Wajah {Mapel} - {Rombel}”**. |
| FR-04 | M | Layar menampilkan kartu sesi aktif: mapel/rombel, jam, tanggal, status, jumlah sudah tercatat. |
| FR-05 | M | Menampilkan petunjuk mengarahkan/menggeser kamera dan menjelaskan daftar tetap tersimpan. |
| FR-06 | M | Kamera memakai kamera belakang; izin diminta saat **Aktifkan Kamera**. |
| FR-07 | M | Scan loop mengirim frame 640 px setiap ±300 ms, satu request in-flight, berhenti saat background/unmount. |
| FR-08 | M | Overlay bbox setiap wajah; warna/status hijau/kuning/merah; label nama untuk matched. |
| FR-09 | M | Siswa matched masuk daftar Hadir state lokal; siswa tetap ada saat keluar frame. |
| FR-10 | M | Dedupe per `studentId`; update similarity/jika status already berubah. |
| FR-11 | M | Siswa `already_recorded` ditandai dan tidak dikirim ulang. |
| FR-12 | M | Guru dapat menghapus siswa dari daftar sebelum submit. |
| FR-13 | M | Tombol **Submit Absensi** membuka modal cross-check. |
| FR-14 | M | Modal memiliki **Tutup** (state dipertahankan) dan **Kirim Absensi**. |
| FR-15 | M | Submit mengirim hanya siswa pending ke `POST /attendance/face/record-bulk`. |
| FR-16 | M | Setelah submit sukses kembali ke layar absensi dan refresh data sesi. |
| FR-17 | M | Jika sesi tertutup/403/404, kamera dan submit dinonaktifkan dengan pesan jelas. |
| FR-18 | M | Tidak ada DB write sebelum submit. |
| FR-19 | M | Foto/frame tidak disimpan di device/server setelah request. |
| FR-20 | M | Error kamera/jaringan/server dipetakan ke pesan yang dapat ditindaklanjuti. |
| FR-21 | S | Pause scan saat modal cross-check terbuka atau app background; resume saat kembali. |
| FR-22 | S | Status FPS/latency ditampilkan untuk diagnosis. |
| FR-23 | S | Pull-to-refresh/refresh sesi sebelum mulai bila sesi berubah. |
| FR-24 | S | Haptic feedback saat siswa ditambahkan/submit sukses. |
| FR-25 | S | Batas maksimum 3 wajah per frame diproses server; sisa wajah tetap diberi box bila dikembalikan. |
| FR-26 | C | Tombol “Hentikan kamera” terpisah. |
| FR-27 | C | Peringatan bila tidak ada siswa terdeteksi setelah 15 detik. |
| FR-28 | C | Ringkasan jumlah pending/already di header daftar. |

---

## 9. UX / UI

### 9.1 Titik masuk

| Layar | Perubahan |
| --- | --- |
| `AttendanceSessionScreen` | Tombol utama **Absensi Wajah** di samping/atas aksi scan QR. |
| `KbmScreen`/`ScheduleListScreen` | Bila sesi sudah dibuka, tombol **Absensi Wajah** tersedia. |
| Layar absensi | Tombol hanya aktif jika sesi `is_open`. |

Tidak ada dua tombol terpisah (single vs grup). Satu tombol membuka satu layar.

### 9.2 Layout mobile

```
┌───────────────────────────────────┐
│ ←  Absensi Wajah        [Refresh] │
│    Matematika — Kelas 7A          │
│    Sesi aktif 07:55–08:55         │
├───────────────────────────────────┤
│  Arahkan kamera ke seluruh wajah  │
│  Geser jika tidak muat...         │
│ ┌───────────────────────────────┐ │
│ │                               │ │
│ │        KAMERA + BBOX          │ │
│ │                               │ │
│ │  [Nama Siswa  92%]            │ │
│ └───────────────────────────────┘ │
│  Memindai • 2 FPS • 320 ms        │
├───────────────────────────────────┤
│  Terdeteksi 12       [Hadir]      │
│  ┌─────────────────────────────┐  │
│  │ Ani     0123...   Hadir  ×  │  │
│  │ Budi    0124...   Hadir  ×  │  │
│  │ ... (scroll)                │  │
│  └─────────────────────────────┘  │
│  [ Submit Absensi (12) ]          │
└───────────────────────────────────┘
```

- Kamera memakai ±55–65% tinggi area konten (bukan 70/30 desktop); daftar di bawah dalam scroll.
- Tablet/landscape boleh memakai 70/30 seperti web; mobile portrait mengutamakan kamera.
- Tombol submit sticky di bawah safe area.
- Target sentuh minimal 44×44 px.

### 9.3 State layar

| State | Tampilan |
| --- | --- |
| Loading sesi | Skeleton; tombol kamera/submit disabled |
| Sesi tertutup/tidak ditemukan | Panel pesan + **Kembali** |
| Kamera belum aktif | Placeholder + penjelasan + **Aktifkan Kamera** |
| Izin kamera ditolak | Pesan + **Buka Pengaturan** + fallback QR/NISN |
| Scanning | Kamera + overlay + badge FPS/latency |
| Ada deteksi | Daftar kanan/bawah bertambah; badge Hadir |
| Modal cross-check | Daftar pending; **Tutup**/**Kirim Absensi** |
| Submitting | Tombol spinner; modal tidak bisa ditutup |
| Sukses | Toast singkat + navigasi kembali |
| Error scan | Banner error; kamera tetap/opsi coba lagi |
| Error submit | Error di modal; state dipertahankan |

### 9.4 Copywriting

| Konteks | Teks |
| --- | --- |
| Tombol masuk | **Absensi Wajah** |
| Judul | **Absensi Wajah {Mapel} - {Rombel}** |
| Petunjuk | “Arahkan kamera ke seluruh wajah siswa. Jika tidak muat dalam satu frame, geser kamera perlahan. Siswa yang sudah terdeteksi tetap tersimpan.” |
| Tombol kamera | **Aktifkan Kamera** |
| Status | “Memindai wajah • {fps} FPS • {latency} ms” |
| Daftar | “{N} siswa siap dicatat” |
| Submit | **Submit Absensi ({N})** |
| Modal title | **Cross-check Absensi Wajah** |
| Modal aksi | **Tutup**, **Kirim Absensi** |
| Sukses | “Absensi wajah tersimpan.” |
| Sesi tertutup | “Sesi absensi sudah ditutup. Buka sesi baru untuk absensi wajah.” |
| Izin kamera | “Akses kamera diperlukan untuk memindai wajah. Aktifkan izin kamera di Pengaturan.” |
| Error submit | “Absensi gagal disimpan. Periksa koneksi lalu coba lagi.” |

### 9.5 Aksesibilitas

- Semua tombol ≥44×44 px, label screen reader.
- Status tidak hanya warna: teks “Hadir”, “Ambigu”, “Tidak dikenal”.
- Overlay menggunakan kontras cukup di atas video.
- Modal bottom sheet mengunci fokus; back button Android menutup modal.
- Hentikan scan saat app background; tidak ada kamera aktif di background.
- Bahasa Indonesia; jam dari server (Asia/Makassar).

---

## 10. Aturan Bisnis & Keamanan

| ID | Aturan |
| --- | --- |
| BR-01 | Scan/submit hanya untuk sesi hari ini yang terbuka. |
| BR-02 | Kandidat hanya siswa aktif di rombel jadwal sesi. |
| BR-03 | Guru hanya boleh mengakses jadwalnya; admin semua. |
| BR-04 | Hanya status `MATCHED` yang masuk daftar; ambiguous/no-match/low quality tidak. |
| BR-05 | Satu siswa hanya satu entry; dedupe per `student_id`. |
| BR-06 | `already_recorded` tidak dikirim ulang. |
| BR-07 | Tidak ada record DB sebelum **Kirim Absensi**. |
| BR-08 | Submit hanya mengirim siswa pending yang dikonfirmasi. |
| BR-09 | Foto/frame tidak disimpan; hanya hasil deteksi/embedding sementara di server. |
| BR-10 | Server menghitung status `HADIR`/`TERLAMBAT`; mobile tidak mengirim jam. |
| BR-11 | Data biometrik tidak masuk log/analytics; jangan log base64/JPEG. |
| BR-12 | API memakai HTTPS + bearer token; token tidak ditulis di log. |
| BR-13 | Jika sesi ditutup di perangkat lain, submit/scan berikutnya gagal 422; mobile refresh status. |

---

## 11. Kontrak API

Base URL `<server>/api/v1`; bearer token. Semua endpoint memakai HTTPS.

### 11.1 Memuat sesi

`GET /attendance/daily/sessions?schedule_event_id={id}`

Response `200`: array [`AttendanceSession`], gunakan sesi `is_open=true` hari ini. Guru hanya melihat sesi jadwalnya.

`GET /attendance/daily/schedules` dapat dipakai untuk metadata mapel/rombel bila tidak dikirim dari navigasi.

### 11.2 Scan frame

`POST /attendance/face/scan`

Multipart:

| Field | Nilai |
| --- | --- |
| `session_id` | UUID sesi aktif |
| `image` | JPEG, ≤5 MB, disarankan ≤640 px |

Response `200`:

```json
{
  "faces": [
    {
      "index": 0,
      "bbox": [100, 80, 320, 360],
      "quality": { "det_score": 0.93, "sharpness": 120, "width": 640, "height": 480 },
      "status": "MATCHED",
      "reason": "MATCHED",
      "message": "Wajah cocok dengan Ani.",
      "similarity": 0.9,
      "student": {
        "id": "uuid",
        "full_name": "Ani",
        "nisn": "0123",
        "rombel_name": "Kelas 7A"
      },
      "already_recorded": false
    }
  ],
  "matched_count": 1,
  "unknown_count": 0,
  "message": "1 wajah terdeteksi; 1 cocok.",
  "width": 640,
  "height": 480,
  "processing_ms": 310
}
```

`faces` dapat berisi `AMBIGUOUS`, `NO_MATCH`, `LOW_QUALITY`, `DUPLICATE`; `matched_count` hanya `MATCHED`. Tanpa wajah → `200 { faces: [], message: "Wajah tidak terdeteksi." }`.

### 11.3 Submit

`POST /attendance/face/record-bulk`

```json
{
  "session_id": "uuid",
  "matches": [
    { "student_id": "uuid", "similarity": 0.9 },
    { "student_id": "uuid-2", "similarity": 0.86 }
  ]
}
```

Response `200`:

```json
{
  "recorded": [
    {
      "student_id": "uuid",
      "full_name": "Ani",
      "already_recorded": false,
      "attendance": {
        "id": "uuid",
        "student_id": "uuid",
        "student_name": "Ani",
        "schedule_event_id": "uuid",
        "date": "2026-11-23",
        "check_in_time": "2026-11-23T00:00:00Z",
        "status": "HADIR",
        "recording_source": "FACE",
        "face_similarity": 0.9
      }
    }
  ],
  "recorded_count": 1,
  "already_count": 0,
  "message": "1 siswa berhasil tercatat."
}
```

### 11.4 Error mapping

| Status/kode | Pesan/aksi mobile |
| --- | --- |
| 401 | Login ulang |
| 403 | “Jadwal ini bukan jadwal mengajar Anda”; kembali |
| 404 sesi | “Sesi tidak ditemukan”; refresh/kembali |
| 422 `Sesi absensi sudah ditutup` | Refresh state; nonaktifkan kamera/submit |
| 422 `Siswa bukan peserta...` | Banner; hapus siswa dari daftar |
| 422 `FACE_TOO_MANY_DETECTED` | “Terlalu banyak wajah”; dekatkan/pecah kelompok |
| 503 `FACE_ENGINE_UNAVAILABLE` | “Layanan wajah belum siap”; QR/manual |
| Network/timeout | Banner; tombol coba lagi; state dipertahankan |

---

## 12. State & Model Data Mobile

```ts
type DetectedStudent = {
  studentId: string;
  fullName: string;
  nisn?: string | null;
  rombelName?: string | null;
  similarity: number;
  alreadyRecorded: boolean;
  firstSeenAt: number;
  lastSeenAt: number;
};

type FaceScanResponse = {
  faces: FaceScanItem[];
  matchedCount: number;
  unknownCount: number;
  message?: string;
  width?: number;
  height?: number;
  processingMs?: number;
};

type FaceAttendanceScreenState = {
  session: AttendanceSession | null;
  cameraPermission: "unknown" | "granted" | "denied";
  scanning: boolean;
  detected: Map<string, DetectedStudent>;
  modal: "none" | "crossCheck" | "submitting";
  error: string | null;
  lastFrame: FaceScanResponse | null;
};
```

Aturan state:

- `detected` di memori saja; tidak ada AsyncStorage.
- Jangan hapus siswa saat wajah keluar frame.
- Hapus hanya lewat aksi guru.
- Modal cross-check memakai snapshot pending; jika scan dihentikan saat modal, tidak ada deteksi baru.
- State hilang saat app ditutup; sesi tetap ada di server, data yang belum submit hilang (dapat dipindai ulang).

---

## 13. Kasus Tepi

| ID | Skenario | Perilaku |
| --- | --- | --- |
| EC-01 | Kamera tidak muat semua siswa | Guru geser; daftar bertambah, tidak reset |
| EC-02 | Wajah keluar frame | Tetap di daftar |
| EC-03 | Siswa sama muncul lagi | Dedupe; update similarity terakhir/tertinggi |
| EC-04 | Dua wajah menunjuk siswa sama | Satu entry |
| EC-05 | Ambiguous/no match | Box label; tidak masuk daftar |
| EC-06 | Siswa sudah tercatat | Badge “Sudah tercatat”; tidak dikirim |
| EC-07 | Wajah blur/gelap | Label kualitas; tidak masuk daftar |
| EC-08 | Izin kamera ditolak | Dialog pengaturan + QR/NISN |
| EC-09 | App background | Hentikan scan/kamera; resume saat active |
| EC-10 | Jaringan lambat | Satu request; FPS turun; tidak antre |
| EC-11 | Submit ganda | Tombol disabled; state idempotent |
| EC-12 | Sesi ditutup saat scan | 422; refresh; matikan kamera/submit |
| EC-13 | Token expired | Login ulang; state sesi di-refresh |
| EC-14 | Server 5xx | Error; state daftar dipertahankan |
| EC-15 | Rotasi layar | Preview/bbox dihitung ulang; state tetap |
| EC-16 | Kamera depan | Default belakang; jika depan, mirror preview & koordinat |
| EC-17 | Tidak ada template siswa | “Tidak dikenal”; QR/manual |
| EC-18 | Submit sebagian sudah tercatat | Tampilkan `already_count`; anggap sukses |
| EC-19 | App ditutup sebelum submit | State hilang; sesi tetap; pindai ulang |
| EC-20 | Banyak wajah >3 | Server proses 3; yang lain tidak di-embed; arahkan kelompok lebih kecil |

---

## 14. Non-Functional Requirements

| Kategori | Target |
| --- | --- |
| Performa scan | P95 request <1,5 detik di jaringan sekolah; 1–2,5 FPS |
| Submit | P95 <2 detik untuk 30 siswa |
| Ukuran frame | ≤640 px, JPEG ≤250 KB (target) |
| Memory | Tidak menyimpan frame lama/base64 setelah request |
| Baterai | Scan berhenti saat background/modal; interval 250–300 ms |
| Keamanan | HTTPS, bearer token, validasi sesi server, tidak log foto/token |
| Privasi | Foto tidak disimpan; embedding hanya di server; analytics tanpa nama |
| Aksesibilitas | 44 px, kontras AA, screen reader, status teks |
| Lokalisasi | Bahasa Indonesia, Asia/Makassar |
| Kompatibilitas | Android 8+, iOS sesuai Expo SDK proyek |
| Crash-free | ≥99,5% sesi |
| Offline | Tidak didukung fase ini; error jelas + retry |

---

## 15. Analytics & KPI

### 15.1 Event

| Event | Properti | Tujuan |
| --- | --- | --- |
| `face_attendance_opened` | `schedule_id`, `session_id` | Adopsi |
| `face_camera_permission` | `result` | Diagnosis izin |
| `face_scan_started` / `stopped` | `session_id` | Penggunaan |
| `face_frame_result` | `matched_count`, `unknown_count`, `processing_ms`, `fps` | Kualitas/kinerja (tanpa nama) |
| `face_student_added` | `session_id` | Volume deteksi |
| `face_student_removed` | `session_id` | Koreksi |
| `face_crosscheck_opened` | `pending_count`, `already_count` | Konversi |
| `face_submit_succeeded` | `recorded_count`, `already_count`, `duration_ms` | Keberhasilan |
| `face_submit_failed` | `status`, `reason_code` | Diagnosis |

Jangan kirim nama, NISN, foto, embedding, atau base64 ke analytics.

### 15.2 KPI

| KPI | Target awal |
| --- | --- |
| Guru memakai Absensi Wajah per hari | ≥60% guru pengguna mobile |
| Rata-rata waktu 30 siswa | <5 menit |
| Submit sukses pertama | ≥95% |
| Koreksi/hapus per sesi | <10% siswa terdeteksi |
| Error kamera/izin | <5% sesi |
| Crash-free | ≥99,5% |
| Insiden foto tersimpan | 0 |

---

## 16. Pengujian & Acceptance Criteria

### 16.1 Unit/Integration

- State reducer: add once, update similarity, keep after frame, remove, already recorded, modal snapshot.
- API client: multipart scan, record payload, error mapping, timeout.
- Permission/background lifecycle.
- Coordinate mapping bbox ke preview portrait/landscape.

### 16.2 E2E/Device

- Login guru, buka sesi, tombol Absensi Wajah.
- Izin kamera granted/denied.
- Mock scan API: matched, ambiguous, no match; daftar bertambah; already recorded.
- Panning beberapa frame: siswa tidak hilang.
- Submit modal close/submit; route kembali; backend record.
- Sesi tertutup, 403, 503, offline.
- Kamera depan/belakang, rotasi, low-end Android, iPhone.

### 16.3 Acceptance criteria

**AC-01 — Satu pintu masuk**

```gherkin
Given guru berada di layar absensi dengan sesi terbuka
When guru melihat aksi absensi
Then hanya ada satu tombol "Absensi Wajah"
And tombol membuka FaceAttendanceScreen
```

**AC-02 — Scan dan daftar**

```gherkin
Given guru mengaktifkan kamera pada sesi terbuka
When server mengembalikan wajah MATCHED untuk siswa A
Then siswa A muncul di daftar dengan label Hadir
And belum ada record baru di backend
```

**AC-03 — Geser kamera**

```gherkin
Given siswa A sudah terdeteksi
When guru menggeser kamera dan siswa A keluar frame
Then siswa A tetap ada di daftar
And ketika siswa B terdeteksi, daftar berisi A dan B
```

**AC-04 — Cross-check**

```gherkin
Given daftar berisi 2 siswa pending
When guru menekan Submit Absensi
Then modal cross-check menampilkan 2 siswa
When guru menekan Tutup
Then daftar tetap berisi 2 siswa
When guru membuka lagi dan menekan Kirim Absensi
Then 2 siswa dikirim ke record-bulk dengan session_id yang benar
```

**AC-05 — Sukses kembali**

```gherkin
Given submit berhasil
Then aplikasi kembali ke layar absensi
And data sesi di-refresh
```

**AC-06 — Sudah tercatat**

```gherkin
Given siswa sudah memiliki record di sesi
When hasil scan mengembalikan already_recorded true
Then siswa tampil sebagai "Sudah tercatat"
And tidak dikirim ulang saat submit
```

---

## 17. Rencana Rilis & Rollout

| Fase | Isi | Estimasi |
| --- | --- | --- |
| 0. Prasyarat | Endpoint scan/record, model SFace, sesi mobile | **Selesai** |
| 1. UI & state | Layar `FaceAttendanceScreen`, kamera, overlay, daftar, modal | 4–5 hari |
| 2. Integrasi | API scan/record, permission, background, error | 2–3 hari |
| 3. QA | Device Android/iPhone, jaringan, sesi, E2E | 2–3 hari |
| 4. Pilot | 1–2 guru/kelas, feature flag, feedback | 1 minggu |
| 5. Rollout | Semua guru | — |

- Feature flag `MOBILE_FACE_ATTENDANCE` (remote/local) untuk pilot.
- Backward compatible: mobile lama tidak terpengaruh; web tetap.
- Backend tidak perlu migration baru.
- Rollback: matikan flag; tombol kembali ke QR/NISN.

---

## 18. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Kamera lambat/zoom crop | Wajah tidak terdeteksi | Petunjuk jarak, bbox, 640 px, geser |
| SFace false match | Siswa salah hadir | Cross-check wajib, tombol hapus, threshold server |
| Latensi jaringan | FPS rendah | Satu in-flight, frame 640, tampilkan status |
| Baterai panas | Perangkat lambat | Pause background/modal, interval 300 ms |
| Izin kamera ditolak | Fitur tidak bisa dipakai | Dialog pengaturan + QR/NISN |
| Foto tersimpan | Risiko privasi | Tidak ada upload storage; hapus buffer; audit |
| Layar kecil | Daftar sempit | Kamera atas, daftar scroll bawah, sticky submit |
| Banyak siswa | Banyak frame | Guru geser; daftar akumulatif; batas 3 wajah/frame |
| Sesi ditutup di tengah | Submit gagal | 422 → refresh, pesan |
| Enrollment belum lengkap | Tidak dikenali | Tampilkan unknown; arahkan admin enrollment |

---

## 19. Dependensi & Asumsi

- Aplikasi mobile memakai React Native/Expo sesuai PRD mobile sebelumnya; kamera memakai stack kamera yang sudah ada.
- Endpoint `/attendance/face/scan` dan `/attendance/face/record-bulk` sudah deployed.
- Sesi absensi mobile sudah memakai `session_id` dan sesi persisten.
- Guru sudah login dan memiliki jadwal hari ini.
- Admin sudah melakukan enrollment template wajah 1:1.
- Jaringan sekolah stabil; HTTPS API.
- Tidak ada kebutuhan offline queue pada fase ini.

**Open questions:**

1. Library kamera final: `expo-camera` vs `react-native-vision-camera` (perlu profiling frame rate di perangkat target).
2. Apakah mobile perlu tombol **Hentikan Kamera** eksplisit atau cukup pause saat modal/background.
3. Apakah guru boleh menghapus siswa yang sudah ada di daftar sebelum submit (diusulkan ya).
4. Apakah perlu fallback upload foto kelas jika kamera live gagal (diusulkan fase berikutnya).
5. Apakah data mapel/rombel akan dikirim dari navigasi atau perlu endpoint context sesi khusus (saat ini memakai data jadwal/sesi yang sudah ada).

---

## 20. Referensi Implementasi

- Web single mode: [`face.tsx`](../apps/frontend/src/pages/attendance/face.tsx)
- Tombol web: [`attendance.tsx`](../apps/frontend/src/pages/attendance.tsx)
- Scan endpoint: [`attendance.py`](../apps/backend/app/api/attendance.py)
- Service scan/record: [`face_attendance.py`](../apps/backend/app/services/face_attendance.py)
- Panduan operasional: [`face-attendance.md`](face-attendance.md)
- Spesifikasi API: [`fastapi_endpoints_specification.md`](fastapi_endpoints_specification.md)

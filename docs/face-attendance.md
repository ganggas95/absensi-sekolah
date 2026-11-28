# Face Attendance (OpenCV SFace + YuNet) — Panduan Operasional

Fitur verifikasi wajah menjadi **alternatif QR/NISN** di halaman Absensi Harian.
Admin mendaftarkan template wajah siswa **satu per satu**; guru dapat memakai
verifikasi satu wajah atau **absensi wajah grup** untuk beberapa siswa dalam satu
foto kelas. Hanya embedding yang disimpan, bukan foto wajah.

Prinsip utama:

- Deteksi memakai **YuNet** (OpenCV Zoo, MIT); recognition memakai **SFace**
  128-d (OpenCV Zoo, Apache-2.0). Tidak ada InsightFace/Cython.
- Hanya **embedding SFace 128-d yang dinormalisasi** yang disimpan.
- Kandidat verifikasi dibatasi ke siswa aktif rombel sesi.
- Margin dihitung **antar siswa**, bukan antar template.
- Enrollment tetap 1:1; absensi kelas memakai satu halaman **Absensi Wajah** dan **tidak** mencatat otomatis sebelum Submit.
- Setiap pendaftaran/penghapusan template masuk ke `face_audit_logs`.

## 1. Prasyarat database & migrasi

- PostgreSQL dengan ekstensi **pgvector**.
- Migrasi `0010_student_faces` membuat skema awal; migrasi
  **`0011_sface_128`** mengganti tabel aktif ke `vector(128)`.

```bash
docker compose run --rm backend alembic upgrade head
```

`0011_sface_128`:

- Memindahkan tabel lama ke `student_faces_insightface_legacy` (tidak dipakai
  matching, disimpan untuk audit/rollback).
- Membuat `student_faces` baru dengan `vector(128)`, `model_name` default
  `sface`, unique hash, dan HNSW.
- **Tidak menyalin** template 512-d karena tidak kompatibel. Semua siswa harus
  **re-enrollment satu per satu**.
- Downgrade memindahkan template SFace ke `student_faces_sface_backup` dan
  mengembalikan tabel InsightFace; tidak menghapus data.

Setelah migrasi, daftar template siswa akan kosong sampai re-enrollment.

## 2. Build backend & model

`apps/backend/Dockerfile` mendukung:

| Arg | Default | Keterangan |
| --- | --- | --- |
| `INSTALL_FACE_DEPS` | `1` | `0` untuk E2E (tanpa OpenCV/SFace, memakai stub) |
| `FACE_MODEL_PREFETCH` | `1` | Unduh YuNet + SFace (±38 MB) ke `/models/sface` saat build |

```bash
# Produksi: model dibake ke image (tidak butuh internet saat runtime)
docker compose build backend

# Tanpa prefetch model; isi volume /models/sface sendiri
docker compose build --build-arg FACE_MODEL_PREFETCH=0 backend
```

- Dependency produksi hanya OpenCV + numpy (+ FastAPI), sehingga build jauh lebih
  cepat dan image lebih kecil daripada InsightFace.
- Model berasal dari OpenCV Zoo:
  - `face_detection_yunet_2023mar.onnx` (MIT, ±228 KB)
  - `face_recognition_sface_2021dec.onnx` (Apache-2.0, ±37 MB)
- `python scripts/download_face_models.py` memverifikasi SHA-256; jalankan
  ulang untuk memperbaiki unduhan rusak.
- `GET /health/face` melaporkan `ready`, `not_loaded`, `unavailable`, atau
  `disabled`.

## 3. Konfigurasi

| Variabel | Default | Keterangan |
| --- | --- | --- |
| `FACE_ENABLED` | `true` | Matikan untuk menonaktifkan endpoint wajah |
| `FACE_ENGINE` | `sface` | `stub` hanya untuk E2E (`E2E_TEST_MODE=1` + DB `*_e2e`) |
| `FACE_MODEL_NAME` | `sface` | Nama model/DB; direktori model `FACE_MODEL_ROOT/sface` |
| `FACE_MODEL_ROOT` | `/models` | Lokasi model |
| `FACE_DET_SIZE` | `640` | Resolusi deteksi single-face |
| `FACE_BULK_DET_SIZE` | `1280` | Resolusi deteksi foto grup |
| `FACE_MIN_BBOX` | `80` | Sisi minimum bbox single-face |
| `FACE_BULK_MIN_BBOX` | `64` | Sisi minimum bbox pada bulk |
| `FACE_MIN_DET_SCORE` | `0.5` | Ambang confidence YuNet |
| `FACE_MAX_YAW` / `FACE_MAX_ROLL` | `30` / `25` | Batas pose (derajat; pitch tidak tersedia dari YuNet) |
| `FACE_MIN_SHARPNESS` | `60` | Variansi Laplacian minimum untuk verifikasi |
| `FACE_ENROLL_MIN_SHARPNESS` | `8` | Ambang lebih longgar untuk enrollment (foto profil/sumber kecil); template disimpan dengan peringatan bila di bawah 60 |
| `FACE_BULK_MIN_SHARPNESS` | `30` | Ambang minimum untuk wajah pada foto grup |
| `FACE_MIN_BRIGHTNESS` | `40` | Rata-rata kecerahan minimum |
| `FACE_MATCH_THRESHOLD` | `0.4` | Cosine similarity minimum SFace (kalibrasi ulang) |
| `FACE_MATCH_MARGIN` | `0.05` | Selisih minimum antara siswa terbaik dan kedua |
| `FACE_MAX_TEMPLATES_PER_STUDENT` | `5` | Batas template per siswa |
| `FACE_ENROLL_MAX_FILES` | `5` | Batas file per pendaftaran |
| `FACE_UPLOAD_MAX_BYTES` | `5242880` | Batas ukuran per foto |
| `FACE_BULK_MAX_FACES` | `25` | Maksimum wajah per foto grup |
| `FACE_BULK_RECOMMENDED_GROUP` | `10` | Rekomendasi jumlah siswa per foto |
| `FACE_TEST_REALTIME_MAX_FACES` | `2` | Wajah terbesar yang diproses per frame realtime |
| `FACE_TEST_REALTIME_DET_SIZE` | `640` | Resolusi deteksi frame realtime |
| `FACE_ATTENDANCE_SCAN_DET_SIZE` | `640` | Resolusi deteksi frame absensi wajah kelas |
| `FACE_ATTENDANCE_SCAN_MAX_FACES` | `3` | Maksimum wajah diproses per frame absensi |
| `FACE_DEDUP_SIMILARITY` | `0.99` | Ambang duplikat template |
| `FACE_INFERENCE_CONCURRENCY` | `2` | Batas inferensi paralel |
| `FACE_USE_VECTOR_INDEX` | `true` | `false` = exact scan tanpa top-k HNSW |
| `FACE_DETECT_ROTATION_FALLBACK` | `true` | Coba rotasi 90/180/270 bila wajah tidak terdeteksi |
| `FACE_WARMUP_ON_STARTUP` | `true` | Muat model saat startup |
| `STUDENT_LATE_TOLERANCE_MINUTES` | `10` | Menit sebelum status `TERLAMBAT` |

## 4. Kalibrasi threshold SFace

Threshold InsightFace lama (0,5) **tidak otomatis cocok** untuk SFace. OpenCV
memberi contoh cosine sekitar 0,363, sedangkan aplikasi ini memakai 0,4 sebagai
titik awal.

1. Re-enrollment 3–5 foto per siswa untuk beberapa siswa uji.
2. Ukur `face_similarity` pada `daily_attendances` untuk match benar/salah.
3. Naikkan `FACE_MATCH_THRESHOLD` bila ada false accept, turunkan bila banyak
   false reject.
4. `FACE_MATCH_MARGIN` mengatasi dua siswa mirip; banyak `AMBIGUOUS` berarti
   perlu foto lebih beragam atau margin lebih tinggi.
5. Validasi di kondisi kelas (cahaya, jarak, hijab/kacamata) sebelum rollout.

## 5. Alur pemakaian

### Enrollment (1:1)

1. Admin membuka **Master Data → Siswa → tombol `Wajah (n)`**.
2. Rekam 1–5 foto lewat stream kamera 1:1 atau `Pilih foto`.
3. Server memakai SFace/YuNet; hanya embedding 128-d yang disimpan.
4. Bila server menolak (422), pending photo dikosongkan agar retry bersih.

### Absensi wajah (satu mode)

1. Guru membuka sesi absensi KBM di **Absensi Harian**.
2. Tombol **Absensi Wajah** membuka `/attendance/face?session_id=...`.
3. Halaman menampilkan judul mapel–rombel, sesi aktif, dan kamera besar (±70%).
4. Guru menekan **Aktifkan kamera**, lalu mengarahkan/menggeser kamera ke seluruh wajah siswa. Setiap wajah yang
   cocok otomatis masuk daftar **Hadir** di panel kanan (state React saja).
5. Siswa tetap tersimpan di daftar saat keluar frame; guru dapat menghapus
   deteksi yang salah.
6. Tombol **Submit Absensi** membuka modal cross-check. **Tutup** mempertahankan
   state, **Kirim Absensi** menyimpan ke backend lewat `record-bulk`.
7. Setelah sukses, kembali ke `/attendance` untuk mencatat siswa terlambat lewat
   QR/NISN/manual.
8. Tidak ada auto-record dan foto kamera tidak disimpan.

### Halaman tes admin

Admin dapat membuka **Master Data → Tes Wajah** (`/management/face-testing`) untuk:

- mengaktifkan kamera atau memilih foto;
- membatasi cakupan ke satu rombel atau semua siswa aktif;
- melihat bbox, status kualitas, dan hingga lima kandidat siswa dengan similarity;
- mencoba threshold/margin sementara tanpa mengubah setting server;
- mode **realtime**: kamera mengirim frame kecil (640 px) setiap ±250 ms, dan label kandidat utama tampil langsung di kamera (stabil 2 frame, hold 800 ms).

Halaman ini **tidak mencatat absensi** dan **tidak menyimpan foto**. Endpoint
`POST /api/v1/management/face-test` dan `/face-test/frame` hanya untuk Admin.
Realtime memakai CPU server: SFace sekitar 187 ms/frame; target praktis 2–3 FPS,
bukan 30 FPS.

## 6. Kamera realtime absensi wajah

- Halaman `/attendance/face` memakai kamera full-frame dan tombol **Aktifkan kamera**.
- Frame kecil (640 px) dikirim ke `/attendance/face/scan` setiap ±300 ms; target
  praktis 1,5–2,5 FPS pada CPU.
- Setiap wajah diberi bbox/label; siswa yang cocok masuk daftar Hadir di state
  React dan tetap tersimpan saat keluar frame.
- Data baru dikirim ke backend setelah guru membuka cross-check dan menekan
  **Kirim Absensi**.
- Foto tidak disimpan.

### Aset detektor front-end

Aset MediaPipe tidak disimpan di Git; jalankan sekali:

```bash
cd apps/frontend
npm run face:assets
```

Docker frontend/CI menjalankannya otomatis. WASM ±14 MB dan model BlazeFace
±224 KB; nginx meng-cache immutable 30 hari. Deployment offline: build image di
mesin ber-internet lalu distribusikan image.

## 7. Privasi, consent, dan retensi (UU PDP 27/2022)

- Embedding adalah data biometrik anak; enrollment hanya setelah consent
  orang tua/wali sesuai kebijakan sekolah.
- Hanya embedding yang disimpan; foto single maupun grup tidak dipersist.
- `face_audit_logs` mencatat aktor, aksi, dan waktu tanpa embedding.
- Template InsightFace lama disimpan di `student_faces_insightface_legacy`
  hanya untuk audit/rollback; hapus setelah masa retensi.
- Purge template: `DELETE /api/v1/management/students/{id}/faces` saat siswa
  lulus/keluar.
- Endpoint enrollment hanya untuk Admin; server/database memakai disk
  terenkripsi sesuai kebijakan sekolah.

## 8. Troubleshooting

| Gejala | Penyebab / tindakan |
| --- | --- |
| `503 FACE_ENGINE_UNAVAILABLE` | Model tidak ada/gagal dimuat; cek `/health/face` dan `/models/sface` |
| Migrasi gagal `CREATE EXTENSION vector` | Ekstensi belum tersedia/role bukan superuser |
| `Template wajah tidak valid (dimensi)` | Model/skema belum SFace 128-d; jalankan migrasi 0011 dan restart |
| Semua foto "wajah terlalu kecil" | Turunkan `FACE_MIN_BBOX`/`FACE_BULK_MIN_BBOX` hanya setelah uji |
| Banyak blur/gelap | Perbaiki pencahayaan; jangan turunkan ambang tanpa uji |
| Verifikasi lambat | Turunkan `FACE_DET_SIZE`/`FACE_BULK_DET_SIZE`, batasi concurrency |
| Wajah tidak dikenali | Cek jumlah template, kualitas, threshold SFace; re-enroll |
| Banyak `AMBIGUOUS` | Tambah template beragam, naikkan margin, atau catat manual |
| Bulk terlalu banyak wajah | Foto 5–10 siswa per kelompok; maksimum 25 |
| `FACE_ENGINE=stub` ditolak | Memang disengaja; hanya E2E |
| Kamera tidak muncul | Gunakan HTTPS/localhost atau tombol Pilih foto |

## 9. Menjalankan pengujian

```bash
# Unit test (SQLite, engine stub) — tidak butuh model
cd apps/backend
python -m pytest -q

# Integrasi pgvector
FACE_TEST_PG_URL="postgresql+psycopg://e2e:e2e-only@127.0.0.1:55432/absensi_e2e" \
  python -m pytest tests/test_face_pgvector.py -q

# Uji model SFace asli (opt-in, butuh cv2 + foto dengan satu wajah)
FACE_TEST_IMAGE=/path/foto.jpg \
FACE_MODEL_ROOT=/models \
  python -m pytest tests/test_face_engine.py -q

# E2E frontend (engine stub, PostgreSQL pgvector)
cd apps/frontend
npm run e2e

# Notebook model + matching
pip install jupyterlab
jupyter lab apps/backend/notebooks/face_attendance_testing.ipynb

# Jupyter container (image backend yang sama, model /models/sface)
export JUPYTER_TOKEN="token-rahasia-anda"
docker compose --profile notebook up -d --build jupyter
# buka http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>
```

Notebook menguji deteksi/quality SFace, threshold/FAR/FRR, margin antar-siswa,
regresi multi-template, performa, dan opsional endpoint API. E2E memakai stub
deterministik; akurasi nyata divalidasi lewat uji model opt-in dan uji manual.

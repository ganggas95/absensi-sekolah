# Absensi Siswa SMPI

MVP sistem absensi untuk Admin dan Guru. Backend memakai FastAPI + PostgreSQL, frontend memakai Next.js Pages Router dan TanStack Query.

## Menjalankan dengan Docker

Untuk akses dari perangkat lain di intranet, salin `.env.example` menjadi `.env`
di root project lalu isi `INTRANET_HOST` dengan hostname yang tercantum pada
sertifikat dan dapat diakses semua client. Ganti `JWT_SECRET_KEY` dan
`ADMIN_PASSWORD` sebelum seed admin pertama. Sediakan `cert/server.key` secara
aman di server; private key tidak disimpan di Git. Jalankan ulang build setelah
mengubahnya:

```bash
cp .env.example .env
# edit INTRANET_HOST, JWT_SECRET_KEY, dan ADMIN_PASSWORD di .env
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed_admin.py
```

Nginx menyajikan aplikasi melalui HTTPS pada port `443` dan mengalihkan HTTP
port `80` ke HTTPS. API diproxy di origin yang sama pada `/api`; port backend
dan frontend tidak dipublikasikan langsung ke jaringan. API docs tersedia di
`https://<INTRANET_HOST>/docs`.

Pasang sertifikat CA publik lokal `cert/myCA.pem` sebagai CA tepercaya pada
perangkat guru (di Android biasanya melalui pengaturan keamanan/credential
storage; nama menu tergantung versi perangkat). Buka aplikasi memakai hostname
yang cocok dengan SAN sertifikat, misalnya `https://intranet.bca.local`; jangan
lanjutkan bila browser masih menampilkan peringatan sertifikat. Sertifikat
yang ada juga mencakup IP `10.47.190.195`, tetapi gunakan hostname bila
memungkinkan. Pastikan DNS intranet mengarah ke server ini.

Buka akses firewall intranet hanya untuk TCP port `443` (dan `80` bila ingin
redirect otomatis). Database tidak memublikasikan port ke host atau intranet;
hanya backend yang terhubung ke jaringan database internal Docker. Login awal
mengikuti `ADMIN_USERNAME` dan `ADMIN_PASSWORD` di `.env`.

Jangan commit atau membagikan `cert/myCA.key` maupun `cert/server.key`.
Batasi akses file key pada server dan distribusikan CA certificate
(`cert/myCA.pem`) ke perangkat melalui kanal tepercaya. Jika private key pernah
ter-commit atau terbagikan, anggap bocor lalu ganti key dan sertifikat terkait.

Docker Compose memakai bind mount dan hot reload saat development. Perubahan
source Python/TypeScript/CSS langsung terlihat tanpa build atau restart.
Jalankan `alembic upgrade head` setelah membuat migration baru.

`AttendanceConfig` mengatur waktu absensi datang/pulang harian, bukan absensi
KBM. Untuk pencatatan KBM, status menjadi terlambat hanya setelah lebih dari
10 menit sejak `start_time` jadwal yang dipilih.

### Face attendance (verifikasi wajah)

Admin dapat merekam template wajah siswa langsung dari stream kamera dan guru
dapat mencatat kehadiran KBM lewat verifikasi wajah (OpenCV SFace + YuNet) atau absensi wajah grup. Kamera juga
menampilkan panduan framing/kualitas wajah secara realtime (MediaPipe, on-device).
Database memakai image
`pgvector/pgvector:pg16`; migrasi `0010_student_faces` membuat ekstensi
`vector` 128-d. Image backend mengunduh model SFace/YuNet saat build agar container
tidak membutuhkan internet saat runtime. Konfigurasi, kalibrasi threshold,
kebijakan privasi, dan troubleshooting ada di
[`docs/face-attendance.md`](docs/face-attendance.md).

### Konfigurasi sekolah

Admin dapat mengubah identitas sekolah, logo, NPSN, visi/misi, dan riwayat kepala sekolah melalui **Master Data → Konfigurasi Sekolah**. Profil juga menyimpan nama yayasan, akreditasi, kontak, dan tempat rapor untuk header/catatan kaki rapor. Profil dipakai oleh sidebar, halaman login, pratinjau/PDF kartu, dan PDF E-Rapor. Logo disimpan di `MEDIA_DIR/school` pada volume media yang sama dengan foto siswa. Riwayat kepala sekolah memakai rentang tanggal; rapor menyimpan snapshot nama/NIP kepala sekolah saat finalisasi.

Migrasi terkait: `0012_school_profile`.

### E-Rapor

E-Rapor admin-only tersedia melalui menu **E-Rapor**. Admin memilih tahun ajaran, semester (Ganjil/Genap), rombel, dan mata pelajaran, lalu mengisi nilai. Tersedia tiga mode:

- **KKM** — sesuai rapor sekolah saat ini: KKM, nilai angka, nilai dalam kata, deskripsi capaian, total/rata-rata/peringkat, ekstrakurikuler, aspek kepribadian, absensi. Rapor diusahakan satu halaman A4; jika konten tidak muat, PDF otomatis memakai kertas F4/Legal Indonesia (215 × 330 mm). Kolom Nilai Huruf tetap satu baris dan kolom Deskripsi Capaian dapat dibungkus.
- **K13** — nilai pengetahuan/keterampilan.
- **Kurikulum Merdeka** — nilai akhir dan deskripsi.

Rapor dapat difinalisasi, dibuka kembali, dan diunduh sebagai PDF A4 satuan atau batch. Master siswa mendukung NIS dan nama orang tua/wali; master rombel mendukung tingkat kelas; master mapel mendukung kategori Wajib/Pilihan/Mulok, urutan, dan KKM default. **Master Data → Ekstrakurikuler** mengelola ekskul per tahun ajaran; ekskul aktif pada tahun rapor otomatis dimuat di editor untuk diisi nilai/keterangannya.

Tempat rapor diatur sekali di **Konfigurasi Sekolah → Tempat Rapor**. Nama orang tua/wali diambil dari master siswa. Tanggal rapor diisi otomatis dari tanggal finalisasi (Asia/Makassar), bukan input manual.

Konfigurasi environment:

- `REPORT_GRADING_MODE=KKM` (default Docker Compose; dapat diubah ke `K13`/`MERDEKA`)
- `REPORT_BATCH_LIMIT=500`

Migrasi terkait: `0013_erapor`, `0014_erapor_headmaster_backfill`, `0015_kkm_rapor`, `0016_ekstrakurikuler`.

## Menjalankan lokal

Backend dijalankan dari `apps/backend` setelah PostgreSQL tersedia:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Mesin verifikasi wajah membutuhkan OpenCV dan model SFace/YuNet:

```bash
pip install -r requirements-face.txt
FACE_MODEL_ROOT=~/.local/share/absensi/models python scripts/download_face_models.py
```

Tanpa dependensi tersebut backend tetap berjalan; endpoint wajah mengembalikan
503 dan `/health/face` melaporkan `unavailable`. Tes backend memakai engine stub.

### Jupyter notebook

Untuk analisis model dan matching (tidak perlu install dependensi face di host):

```bash
export JUPYTER_TOKEN="token-rahasia-anda"
docker compose --profile notebook up -d --build jupyter
# buka http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>
```

Notebook ada di `apps/backend/notebooks/face_attendance_testing.ipynb`; lihat
`apps/backend/notebooks/README.md`. Service ini memakai image backend yang sama,
jadi model SFace/YuNet di `/models/sface` tersedia.

Frontend membutuhkan aset detektor wajah untuk panduan kamera realtime. Jalankan
sekali dari `apps/frontend` (Docker/CI melakukannya otomatis):

```bash
npm run face:assets
```

Format kode backend dengan Black (jalankan dari `apps/backend`):

```bash
pip install -r requirements-dev.txt
black .
```

Untuk memeriksa format tanpa mengubah file, jalankan `black --check .`.

Frontend:

```bash
npm install
npm run dev
```

Frontend end-to-end testing with Playwright uses its own disposable database and Docker Compose project. See [`docs/frontend-e2e-testing.md`](docs/frontend-e2e-testing.md) for setup and commands.

## Struktur modular

- Backend endpoints are grouped by feature in `apps/backend/app/api/`; `main.py` configures the app and includes those routers.
- Frontend routes stay in the Pages Router. Shared domain types live in `apps/frontend/src/types/`, and `styles/globals.css` imports the feature-specific stylesheets.
- Student cards are available from the admin navigation. Individual and bulk downloads use CR80 PDFs with front/back pages and QR codes containing each student's UUID. Existing `photo_url` values appear in previews; exported PDFs use initials until a photo-upload/storage source is available to the backend.

## Status MVP

Sudah tersedia auth JWT + refresh cookie, RBAC Admin/Guru, CRUD master data Tahun Ajaran/User/Guru/Mata Pelajaran/Rombel/Siswa, assignment Guru Mapel, Jadwal Mapel mingguan, Jadwal Ujian, pencatatan absensi harian, absensi KBM/ujian, kartu pelajar/ujian, laporan ekspor, upload foto, konfigurasi sekolah, dan E-Rapor admin-only, beserta migration dan halaman admin mobile-first.

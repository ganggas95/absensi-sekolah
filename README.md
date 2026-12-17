# Absensi Siswa SMPI

MVP sistem absensi untuk Admin dan Guru. Backend memakai FastAPI + PostgreSQL, frontend memakai Next.js Pages Router dan TanStack Query.

## Versi dan rilis

Aplikasi memakai **Semantic Versioning** dengan sumber tunggal di file `VERSION`
(versi saat ini dapat dilihat dengan `python3 scripts/version.py info`). Versi tampil di halaman login/sidebar dan tersedia
sebagai JSON publik di `GET /api/v1/version`, lengkap dengan commit build dan
revisi database (Alembic head).

```bash
python3 scripts/version.py info     # versi, tag, alembic head
python3 scripts/version.py check    # validasi changelog, versi, migrasi
python3 scripts/version.py bump minor
```

Kebijakan versi, alur RC/hotfix, dan rollback dijelaskan di
[`docs/release-process.md`](docs/release-process.md). Riwayat perubahan ada di
[`CHANGELOG.md`](CHANGELOG.md).

## Deployment produksi

Produksi memakai image rilis dari GHCR (tag eksplisit, tanpa bind mount source),
nginx HTTPS, dan migrasi otomatis sebelum backend dinyalakan:

```bash
cp .env.production.example .env.production
# isi APP_VERSION, INTRANET_HOST, password, JWT_SECRET_KEY, dst.
INTRANET_HOST=intranet.bca.local SCHOOL_HOST_IP=192.168.8.10 \
  ./scripts/generate_intranet_cert.sh
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
docker compose --env-file .env.production -f docker-compose.prod.yml \
  run --rm --no-deps backend python scripts/seed_admin.py
```

Panduan lengkap (sertifikat intranet, GHCR, backup, upgrade, rollback,
troubleshooting): [`docs/production-deployment.md`](docs/production-deployment.md).
Jangan commit `.env.production`, `cert/`, atau backup database.

## Menjalankan development (Docker)

Untuk pengembangan lokal, gunakan `docker-compose.yml` (HTTP port `80`, bind
mount, dan hot reload):

```bash
cp .env.example .env
# edit INTRANET_HOST, JWT_SECRET_KEY, dan ADMIN_PASSWORD di .env
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python scripts/seed_admin.py
```

Nginx development menyajikan aplikasi pada `http://<INTRANET_HOST>` dan API
docs di `http://<INTRANET_HOST>/docs`; port backend/frontend tidak
dipublikasikan langsung. Database memakai network internal Docker tanpa port
host. HTTPS, sertifikat, dan batasan firewall hanya relevan untuk deployment
produksi (lihat bagian sebelumnya).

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

### Guru Ekskul

Admin dapat membuat akun dengan peran **Guru Ekskul**, melengkapinya dengan profil guru, lalu menetapkannya sebagai pembina di **Master Data → Ekstrakurikuler → Kelola**. Admin, Guru Ekskul, dan Guru Mapel yang ditunjuk sebagai pembina dapat menambah, menonaktifkan, serta mengaktifkan kembali peserta pada kegiatan yang ditugaskan melalui menu **Peserta Ekskul** di ruang kerja ekskul. Jadwal mingguan dikelola di **Data Jadwal → Jadwal Ekskul**. Server menolak slot yang bertabrakan dengan jadwal mengajar pembina atau jadwal ekskul lain yang ia bina.

Guru Ekskul login ke ruang kerja `/ekskul` untuk mengelola peserta, membuka pertemuan, mencatat kehadiran, dan mengisi nilai per semester. Peserta baru berlaku untuk pertemuan berikutnya; riwayat yang sudah ada tidak berubah. Daftar hadir dibekukan saat pertemuan dibuka, sehingga perubahan peserta atau jadwal tidak mengubah riwayat. Nilai terkunci untuk siswa yang rapornya sudah final. Nilai yang diisi guru otomatis tampil pada rapor siswa; daftar ekstrakurikuler rapor mengikuti peserta aktif atau siswa yang memiliki nilai guru. Nilai guru menjadi sumber utama, sedangkan nilai manual hanya dipertahankan bila guru belum mengisi nilai. Perubahan pada rapor FINAL tidak disentuh.

Migrasi terkait: `0023_guru_ekskul`.

### Konfigurasi sekolah

Admin dapat mengubah identitas sekolah, logo, NPSN, visi/misi, dan riwayat kepala sekolah melalui **Master Data → Konfigurasi Sekolah**. Profil juga menyimpan nama yayasan, akreditasi, kontak, dan tempat rapor untuk header/catatan kaki rapor. Profil dipakai oleh sidebar, halaman login, pratinjau/PDF kartu, dan PDF E-Rapor. Logo disimpan di `MEDIA_DIR/school` pada volume media yang sama dengan foto siswa. Riwayat kepala sekolah memakai rentang tanggal; rapor menyimpan snapshot nama/NIP kepala sekolah saat finalisasi.

Migrasi terkait: `0012_school_profile`.

### E-Rapor

E-Rapor admin-only tersedia melalui menu **E-Rapor**. Admin memilih tahun ajaran, semester (Ganjil/Genap), rombel, dan mata pelajaran, lalu mengisi nilai. Tersedia tiga mode:

- **KKM** — sesuai rapor sekolah saat ini: KKM, nilai angka, nilai dalam kata, predikat, deskripsi capaian, total/rata-rata/peringkat, ekstrakurikuler, aspek kepribadian, absensi. Ukuran kertas (A4, F4, atau kustom 200–330 × 200–500 mm) dan margin diatur eksplisit di **Pengaturan Kertas**; tidak ada lagi fallback otomatis A4 → F4, sehingga rapor panjang dapat terpecah ke halaman berikutnya bila konten melebihi kertas yang dipilih. Kolom Nilai Huruf dan Predikat tetap satu baris dan kolom Deskripsi Capaian dapat dibungkus.
- **K13** — nilai pengetahuan/keterampilan.
- **Kurikulum Merdeka** — nilai akhir dan deskripsi.

Rapor dapat difinalisasi, dibuka kembali, dan diunduh sebagai PDF (A4/F4/kustom) satuan atau batch. Di halaman Rapor Siswa, tombol **Finalisasi Rombel** memfinalisasi semua rapor DRAFT pada tahun ajaran, semester, dan rombel yang dipilih; rapor yang belum lengkap dilewati dan dilaporkan, sedangkan rapor FINAL tidak berubah. Admin juga dapat mengoreksi peringkat siswa melalui tombol **Edit peringkat** di halaman Rapor Siswa: isi angka untuk peringkat manual, `-` untuk menampilkan tanpa peringkat, atau kosongkan untuk kembali ke peringkat otomatis. Koreksi hanya berlaku untuk siswa tersebut dan tidak mengubah peringkat siswa lain. Master siswa mendukung NIS dan nama orang tua/wali; master rombel mendukung tingkat kelas; master mapel mendukung kategori Wajib/Pilihan/Mulok, urutan, dan KKM default. **Master Data → Ekstrakurikuler** mengelola ekskul per tahun ajaran; ekskul aktif pada tahun rapor otomatis dimuat di editor untuk diisi nilai/keterangannya.

Penilaian terpadu mencakup **Pembahasan/Materi**, **Nilai Harian Pengetahuan/Keterampilan** pada tab sesi absensi, **Nilai Ujian** untuk Mid Semester dan Ujian Semester, **Komposisi Nilai** berversi, serta **Dasbor Akademik**. Nilai Semester dihitung dari komponen yang dipilih dan tidak dapat ditimpa manual saat komposisi aktif. Rapor FINAL menyimpan snapshot komponen dan bobot. Lihat [penilaian-terpadu.md](docs/penilaian-terpadu.md).

**Pengaturan E-Rapor** (sub-menu E-Rapor) mengatur ukuran kertas, margin, dan mode rapor **per tahun ajaran**. Menyimpan pengaturan akan mengubah semua rapor DRAFT pada tahun tersebut; rapor FINAL tetap memakai snapshot mode, kertas, dan margin saat finalisasi. Mode dikunci per tahun ajaran (tidak ada override per kartu). Setiap perubahan tercatat di riwayat pengaturan. Pengaturan kertas lama pada Konfigurasi Sekolah tetap dipakai sebagai fallback untuk tahun yang belum memiliki pengaturan.

Tempat rapor diatur sekali di **Konfigurasi Sekolah → Tempat Rapor**. Nama orang tua/wali diambil dari master siswa. Tanggal rapor diisi otomatis dari tanggal finalisasi (Asia/Makassar), bukan input manual.

Konfigurasi environment:

- `REPORT_GRADING_MODE=KKM` (default Docker Compose; dapat diubah ke `K13`/`MERDEKA`)
- `REPORT_BATCH_LIMIT=500`

Predikat dihitung dari KKM mapel. Tanpa Panjang Interval dipakai aturan lama **A ≥ KKM+10, B ≥ KKM, C ≥ KKM−10, D < KKM−10**. Bila Panjang Interval diisi, dipakai **D < KKM, C ≤ KKM + interval, B ≤ KKM + 2×interval, A selebihnya** dengan dua batas turunan dibulatkan setengah ke atas ke bilangan bulat. Bila KKM kosong dipakai fallback 90/80/70. Rapor `DRAFT` dihitung ulang oleh migrasi `0019_predicate_from_kkm`, sedangkan `FINAL` tetap snapshot historis.

Migrasi terkait: `0013_erapor`, `0014_erapor_headmaster_backfill`, `0015_kkm_rapor`, `0016_ekstrakurikuler`, `0017_subject_erapor_order`, `0018_report_paper_settings`, `0019_predicate_from_kkm`, `0020_erapor_settings`, `0021_erapor_snapshots`, `0022_interval_length`, `0023_guru_ekskul`, `0024_report_rank_override`.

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

Rilis stabil **1.4.0** mencakup auth JWT + refresh cookie, RBAC Admin/Guru, CRUD master data Tahun Ajaran/User/Guru/Mata Pelajaran/Ekstrakurikuler/Rombel/Siswa, assignment Guru Mapel, Jadwal Mapel mingguan, Jadwal Ujian, pencatatan absensi harian, absensi KBM/ujian, absensi guru, verifikasi wajah, kartu pelajar/ujian, laporan PDF/Excel, upload foto, konfigurasi sekolah, E-Rapor Admin dan Guru (KKM/K13/Merdeka, pengaturan kertas, PDF satuan/batch), serta penilaian terpadu (materi sesi, nilai harian, Mid/UAS, komposisi nilai, dan Dasbor Akademik), beserta 25 migrasi Alembic dan UI mobile-first.

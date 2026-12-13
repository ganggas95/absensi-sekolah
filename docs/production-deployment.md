# Deployment Produksi

Panduan ini untuk memasang **Absensi Siswa SMPI** di server sekolah (on-premise,
jaringan intranet) memakai image rilis dari GHCR.

- Kebijakan versi dan alur rilis: [`release-process.md`](release-process.md)
- Konfigurasi pengembangan lokal: [`../README.md`](../README.md)

## 1. Arsitektur deployment

```text
Perangkat guru (HTTPS + kamera)
            │
        nginx :80/:443  ── redirect HTTP, TLS, security header
         │          │
   frontend:3000  backend:8000  ── hanya di jaringan Docker
                       │
                    db:5432 (pgvector/pgvector:pg16, internal)
```

- Hanya nginx yang mempublikasikan port ke host (`80`, `443`).
- Database berada di network Docker `internal`, tanpa port host.
- `migrate` (one-shot) menjalankan `alembic upgrade head` sebelum backend
  dinyalakan.
- Volume persisten: `postgres_data` dan `student_photos`.

## 2. Prasyarat server

- Linux server (disarankan Ubuntu 22.04/24.04 LTS), IP LAN statis.
- Docker Engine 24+ dan Docker Compose v2.20+ (`service_completed_successfully`
  didukung).
- DNS intranet: `INTRANET_HOST` mengarah ke IP server.
- Firewall: buka TCP `22`, `80`, `443` hanya dari jaringan sekolah.
- Sumber daya disarankan: 4 vCPU, 8 GB RAM, 40 GB disk kosong (model wajah dan
  foto siswa memakai ruang tambahan).
- Akses ke GHCR bila paket image bersifat privat.

## 3. Ambil bundel deployment

Unduh `absensi-smpi-1.0.0-deploy.tar.gz` dari GitHub Release, lalu:

```bash
sudo mkdir -p /opt/absensi-smpi
sudo chown "$USER":"$USER" /opt/absensi-smpi
tar -xzf absensi-smpi-1.0.0-deploy.tar.gz -C /opt/absensi-smpi
cd /opt/absensi-smpi
```

Bundel berisi `docker-compose.prod.yml`, `.env.production.example`,
`nginx/default.prod.conf`, `scripts/generate_intranet_cert.sh`, dan
`CHANGELOG.md`.

## 4. Buat sertifikat HTTPS intranet

Kamera (absensi wajah) hanya berfungsi pada secure context. Jangan jalankan
produksi tanpa HTTPS.

```bash
cd /opt/absensi-smpi
INTRANET_HOST=intranet.bca.local \
SCHOOL_HOST_IP=192.168.8.10 \
./scripts/generate_intranet_cert.sh
```

Hasil di `cert/`:

- `myCA.pem` → pasang sebagai CA tepercaya di setiap perangkat guru.
- `server.crt` + `server.key` → dipasang nginx.
- `myCA.key` → **rahasia**, jangan dibagikan; simpan di tempat aman.

Sertifikat server berlaku 397 hari. Perpanjang dengan `--force` sebelum
kedaluwarsa; selama CA yang sama dipakai, perangkat tidak perlu memasang CA
ulang. Jangan commit `cert/`.

## 5. Siapkan environment produksi

```bash
cp .env.production.example .env.production
chmod 600 .env.production
```

Isi minimal nilai berikut:

| Variabel | Catatan |
| --- | --- |
| `APP_VERSION` | Versi rilis, mis. `1.0.0` (bukan `latest`) |
| `INTRANET_HOST` | Hostname pada DNS dan sertifikat |
| `SCHOOL_HOST_IP` | IP LAN server, bukan IP container |
| `POSTGRES_PASSWORD` | Password acak |
| `DATABASE_URL` | Samakan password; URL-encode karakter khusus |
| `JWT_SECRET_KEY` | `openssl rand -base64 48` |
| `ADMIN_PASSWORD` | Diganti sebelum seed admin |
| `CORS_ORIGINS` | `https://<INTRANET_HOST>` |

Membuat nilai acak:

```bash
openssl rand -base64 48   # JWT_SECRET_KEY
openssl rand -hex 24      # POSTGRES_PASSWORD (hex aman untuk URL)
```

> `--env-file .env.production` wajib pada setiap perintah Compose: file itu
> dipakai untuk interpolasi (`APP_VERSION`, `DATABASE_URL`) sekaligus variabel
> runtime container. Jangan mengandalkan `.env` pengembangan.

Jika password memuat karakter khusus, URL-encode pada `DATABASE_URL`
(`@` → `%40`, `:` → `%3A`, `/` → `%2F`).

## 6. Login ke GHCR (bila paket privat)

Buat GitHub Personal Access Token dengan scope `read:packages`, lalu:

```bash
echo "$GHCR_TOKEN" | docker login ghcr.io -u <github-username> --password-stdin
```

## 7. Deploy pertama

```bash
cd /opt/absensi-smpi
docker compose --env-file .env.production -f docker-compose.prod.yml pull
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
```

Compose akan menjalankan `db` → `migrate` (`alembic upgrade head`) → `backend`
→ `frontend` → `nginx`. Periksa status sampai seluruh service `healthy`:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml ps
```

Buat admin pertama (hanya sekali):

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml \
  run --rm --no-deps backend python scripts/seed_admin.py
```

Ganti password admin setelah login pertama melalui menu profil.

## 8. Verifikasi

```bash
curl --cacert cert/myCA.pem https://intranet.bca.local/api/v1/version
```

Periksa:

- `version` sama dengan `APP_VERSION`.
- `database.latest` dan `database.revision` sama (`0018_report_paper_settings`
  untuk 1.0.0) dan `up_to_date` bernilai `true`.
- Login admin di `https://intranet.bca.local` berhasil.
- Buka halaman absensi wajah dari HP guru: kamera meminta izin dan tidak ada
  peringatan sertifikat.
- Label versi tampil di halaman login/sidebar.

## 9. Backup

Backup otomatis ke `backups/`:

```bash
cd /opt/absensi-smpi
./scripts/backup_db.sh
```

Jadwalkan harian lewat cron (contoh 01.30) dan salin ke luar server:

```cron
30 1 * * * cd /opt/absensi-smpi && ./scripts/backup_db.sh >> backups/backup.log 2>&1
```

Uji restore secara berkala. Backup database tidak mencakup foto siswa
(volume `student_photos`); cadangkan volume tersebut bila diperlukan:

```bash
docker run --rm -v absensi-smpi_student_photos:/data -v "$PWD/backups":/backup \
  alpine tar -czf /backup/student-photos-$(date +%F).tar.gz -C /data .
```

## 10. Upgrade versi

1. Catat versi saat ini dan buat backup:

   ```bash
   curl --cacert cert/myCA.pem -fsS https://intranet.bca.local/api/v1/version
   ./scripts/backup_db.sh
   ```

2. Ubah `APP_VERSION` di `.env.production` ke versi baru.
3. Tarik image dan jalankan ulang:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml pull
   docker compose --env-file .env.production -f docker-compose.prod.yml up -d
   ```

4. Verifikasi `/api/v1/version` dan lakukan smoke test: login, absensi harian,
   absensi wajah, buka satu rapor.

Service `migrate` berjalan otomatis sebelum backend baru. Jika migrasi gagal,
backend tidak akan dinyalakan; periksa `logs migrate` dan pulihkan dari backup
bila perlu.

## 11. Rollback

Rollback aplikasi (paling aman, tanpa menyentuh database):

```bash
# ubah APP_VERSION di .env.production ke versi sebelumnya
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
```

Rollback database hanya bila rollback aplikasi tidak cukup:

```bash
docker compose --env-file .env.production -f docker-compose.prod.yml stop backend frontend nginx
docker compose --env-file .env.production -f docker-compose.prod.yml exec -T db \
  sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists' \
  < backups/absensi-YYYYmmdd-HHMMSS.dump
# cocokkan APP_VERSION dengan versi database, lalu:
docker compose --env-file .env.production -f docker-compose.prod.yml up -d
```

## 12. Operasional rutin

- **Monitoring**: healthcheck Docker + `GET /api/v1/version`; pasang uptime
  monitor internal untuk `https://<host>/health`.
- **Log**: rotasi otomatis `json-file` 10 MB × 5 per container. Lihat dengan:

  ```bash
  docker compose --env-file .env.production -f docker-compose.prod.yml logs -f --tail=100 backend
  ```

- **Disk**: backup dan image lama menumpuk. Hapus image tak terpakai dengan
  hati-hati (`docker image prune`), jangan pernah `docker system prune --volumes`
  di server produksi.
- **Rotasi rahasia**: mengganti `JWT_SECRET_KEY` membuat semua sesi logout.
  Ganti `POSTGRES_PASSWORD` bersamaan dengan `DATABASE_URL`.
- **Perpanjangan sertifikat**: jalankan ulang generator dengan `--force`, lalu
  `docker compose ... restart nginx`.

## 13. Troubleshooting

| Gejala | Penyebab umum | Tindakan |
| --- | --- | --- |
| `nginx` restart loop | `cert/server.crt` atau `server.key` tidak ada | Jalankan `scripts/generate_intranet_cert.sh` |
| `backend` unhealthy | DB belum siap, `DATABASE_URL` salah/karakter tidak di-encode | Periksa `logs db backend migrate` |
| `migrate` exit non-zero | Migrasi gagal atau DB versi lama tidak kompatibel | Jangan paksa `up`; periksa log, restore backup bila perlu |
| Guru tidak bisa absen ("di luar jaringan sekolah") | `SCHOOL_HOST_IP` salah atau client di jaringan lain | Perbaiki `SCHOOL_HOST_IP`/`SCHOOL_NETWORK_CIDRS` |
| Kamera tidak muncul di HP | Akses lewat HTTP atau CA belum terpasang | Gunakan `https://<host>`, pasang `myCA.pem` |
| `pull` 401/403 dari GHCR | Belum login atau token tidak punya `read:packages` | Ulangi `docker login ghcr.io` |
| Versi di UI berbeda dengan `/api/v1/version` | Image frontend lama/cache | `docker compose ... pull` dan pastikan `APP_VERSION` sama |

## 14. Keamanan

- Jangan pernah commit `.env.production`, `cert/`, atau backup database.
- Batasi akses `cert/myCA.key` dan `cert/server.key` (mode 600, pemilik root).
- Ganti seluruh nilai placeholder sebelum deploy; `ADMIN_PASSWORD` default tidak
  boleh dipakai.
- Jangan mempublikasikan port `5432`, `8000`, atau `3000` ke host.
- Gunakan versi eksplisit; `latest` hanya untuk uji coba.
- Simpan backup di luar server dan uji restore minimal sekali per semester.

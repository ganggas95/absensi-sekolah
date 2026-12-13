# Proses Rilis & Kebijakan Versi

Dokumen ini adalah acuan resmi untuk memberi versi, merilis, dan melakukan
rollback **Absensi Siswa SMPI**. Untuk instalasi server, lihat
[`production-deployment.md`](production-deployment.md).

## 1. Skema versi

Sistem memakai **Semantic Versioning 2.0.0** dengan format:

```text
MAJOR.MINOR.PATCH[-prerelease][+build]
contoh: 1.0.0, 1.1.0, 1.1.1, 1.2.0-rc.1
```

| Komponen | Kapan dinaikkan | Contoh perubahan |
| --- | --- | --- |
| **MAJOR** | Ada breaking change yang memerlukan tindakan operator atau memutus klien lama | Menghapus field/endpoint API v1, mengubah arti status absensi, migrasi DB yang tidak kompatibel |
| **MINOR** | Fitur baru yang kompatibel ke belakang | Menu E-Rapor Guru, pengaturan kertas rapor, endpoint baru |
| **PATCH** | Perbaikan bug tanpa perubahan kontrak | Salah hitung rata-rata rapor, perbaikan layout PDF |
| **prerelease** | Kandidat rilis untuk UAT/staging | `1.1.0-rc.1`, `1.1.0-rc.2` |
| **build** | Metadata build, tidak memengaruhi prioritas versi | `1.0.0+20261214` |

Aturan praktis untuk sistem ini:

- Rilis yang mengubah **Alembic revision** belum tentu MAJOR; yang menentukan
  adalah apakah operator harus melakukan langkah manual atau data lama tidak
  kompatibel. Migrasi aditif (kolom/tabel baru dengan default aman) biasanya
  MINOR/PATCH.
- Perubahan pada **aplikasi mobile guru** yang memakai API v1 harus tetap
  kompatibel sampai aplikasi mobile diperbarui; jika tidak, naikkan MAJOR dan
  pertahankan endpoint lama minimal satu siklus rilis.
- Versi **database tidak sama** dengan versi aplikasi. Database punya revisi
  Alembic sendiri (`0018_report_paper_settings` pada 1.0.0). Catat keduanya di
  catatan rilis.

## 2. Sumber kebenaran versi

`VERSION` di root repository adalah satu-satunya sumber kebenaran. Semua nilai
lain diturunkan darinya:

| File | Isi | Dipakai oleh |
| --- | --- | --- |
| `VERSION` | `1.0.0` | Semua tooling dan CI |
| `apps/backend/app/version.py` | `VERSION` Python | FastAPI, `/health`, `/api/v1/version` |
| `apps/frontend/package.json` | `version` | npm, label UI |
| `apps/frontend/package-lock.json` | `version` root | `npm ci` yang konsisten |
| `apps/frontend/src/lib/version.ts` | `APP_VERSION` | Label versi di UI |
| `CHANGELOG.md` | Bagian `## [x.y.z]` | GitHub Release |
| Git tag | `vx.y.z` | CI rilis dan rollback |

Jangan mengedit file turunan secara manual. Gunakan:

```bash
python3 scripts/version.py info          # versi, tag, alembic head
python3 scripts/version.py check         # validasi semua file + migrasi
python3 scripts/version.py sync          # tulis ulang file turunan
python3 scripts/version.py notes         # catatan rilis dari CHANGELOG
```

`check` gagal bila versi tidak sinkron, CHANGELOG belum diisi, tag tidak cocok,
atau Alembic memiliki lebih dari satu head. Pemeriksaan yang sama dijalankan
CI pada setiap push dan sebelum image rilis dibangun.

## 3. Kanal rilis

| Kanal | Tag | Image | Penggunaan |
| --- | --- | --- | --- |
| Stabil | `v1.2.3` | `:1.2.3`, `:1.2`, `:latest` | Produksi sekolah |
| Pra-rilis | `v1.3.0-rc.1` | `:1.3.0-rc.1`, `:1.3` | Staging/UAT |
| Dev | tanpa tag | dibangun lokal | Pengembangan |

Produksi **wajib memakai versi eksplisit** (`APP_VERSION=1.2.3`), bukan
`latest`, agar rollback deterministik.

## 4. Alur rilis stabil

1. Buat branch dari `main` dan implementasikan perubahan.
2. Tambahkan/ubah tes (backend pytest, frontend unit, Playwright E2E untuk
   perubahan UI).
3. Tentukan jenis kenaikan versi, lalu jalankan dari root:

   ```bash
   python3 scripts/version.py bump minor   # atau patch / major
   # lengkapi bagian baru di CHANGELOG.md
   python3 scripts/version.py check
   ```

4. Commit perubahan kode + versi + changelog. Jangan mencampur beberapa fitur
   besar dalam satu rilis.
5. Buka pull request. CI wajib hijau: backend tests, frontend unit, E2E,
   version check.
6. Setelah merge ke `main`, pastikan working tree bersih dan HEAD adalah commit
   yang akan dirilis:
7. Buat annotated tag:

   ```bash
   git tag -a v1.1.0 -m "Absensi Siswa SMPI 1.1.0"
   git push origin main v1.1.0
   ```

8. Workflow **Release** berjalan otomatis pada tag:
   - memverifikasi `VERSION`, `CHANGELOG`, tag, dan Alembic head;
   - menjalankan backend tests, frontend unit/build, dan E2E penuh;
   - membangun dan mendorong image ke GHCR dengan label OCI;
   - membuat GitHub Release berisi catatan rilis dan bundel deployment
     (`docker-compose.prod.yml`, contoh env, konfigurasi nginx, generator
     sertifikat).
9. Deploy mengikuti [`production-deployment.md`](production-deployment.md).

## 5. Alur pra-rilis (RC)

Gunakan RC untuk UAT sebelum menyentuh server produksi:

```bash
python3 scripts/version.py bump minor       # 1.1.0 (belum dirilis)
python3 scripts/version.py prerelease rc    # 1.1.0-rc.1
# isi CHANGELOG untuk 1.1.0-rc.1, commit, tag v1.1.0-rc.1
```

Setelah UAT lolos:

```bash
python3 scripts/version.py promote          # 1.1.0
# gabungkan catatan RC ke bagian 1.1.0, lalu commit dan tag v1.1.0
```

RC tidak pernah dipakai di produksi. `latest` hanya diperbarui untuk versi
stabil.

## 6. Hotfix

Hotfix dibuat dari tag produksi yang bermasalah, bukan dari `main` yang mungkin
sudah berisi fitur setengah jadi:

```bash
git switch -c hotfix/1.1.1 v1.1.0
# perbaiki bug + tambah tes regresi
python3 scripts/version.py bump patch       # 1.1.1
# isi CHANGELOG 1.1.1
python3 scripts/version.py check
git commit -am "fix: ..."
git tag -a v1.1.1 -m "Absensi Siswa SMPI 1.1.1"
git push origin hotfix/1.1.1 v1.1.1
```

Setelah rilis, merge hotfix kembali ke `main` agar perbaikan tidak hilang.

## 7. Aturan migrasi database

- Setiap perubahan skema harus punya migrasi Alembic dengan `revision` dan
  `down_revision` yang jelas; satu head saja.
- Gunakan pola **expand → migrate → contract** untuk perubahan besar:
  tambahkan kolom/tabel baru dengan default aman pada rilis N, isi data, baru
  hapus struktur lama pada rilis N+1. Dengan begitu rollback aplikasi satu
  versi masih mungkin tanpa restore database.
- Kolom wajib baru harus memakai `server_default` atau nullable agar aman untuk
  tabel yang sudah berisi data.
- Uji migrasi pada salinan database produksi sebelum rilis.
- Jangan menjalankan `alembic downgrade` di produksi tanpa backup terbaru dan
  persetujuan operator. Rollback aplikasi lebih aman daripada downgrade skema.

## 8. Checklist pra-rilis

- [ ] `python3 scripts/version.py check` lulus.
- [ ] `CHANGELOG.md` berisi tanggal, ringkasan, dan Alembic head.
- [ ] `apps/backend/.venv/bin/python -m pytest -q` lulus.
- [ ] `npm run test:unit` dan `npm run build` lulus di `apps/frontend`.
- [ ] `npm run e2e` lulus untuk perubahan UI.
- [ ] Migrasi diuji pada database dengan data (bukan hanya database kosong).
- [ ] Tidak ada `.env`, kunci, sertifikat, atau data siswa yang ikut ter-commit.
- [ ] Backup database produksi terbaru tersedia sebelum upgrade.
- [ ] Catatan rilis menjelaskan langkah operator (jika ada).

## 9. Rollback

Rollback aplikasi (tanpa mengubah database):

1. Ubah `APP_VERSION` di `.env.production` ke versi stabil sebelumnya.
2. `docker compose --env-file .env.production -f docker-compose.prod.yml up -d`
3. Pastikan `/api/v1/version` menampilkan versi lama dan `database.up_to_date`
   tetap `true`. Jika rilis baru menambah migrasi, backend lama harus tetap
   kompatibel (lihat aturan expand-contract).

Jika rollback aplikasi tidak cukup:

1. Hentikan backend/frontend: `docker compose ... stop backend frontend nginx`
2. Restore database dari backup terbaru.
3. Set `APP_VERSION` ke versi yang cocok dengan isi database.
4. Nyalakan kembali stack dan verifikasi `/api/v1/version`.

## 10. Visibilitas versi saat berjalan

| Lokasi | Isi |
| --- | --- |
| `GET /api/v1/version` | Versi aplikasi, API, commit, tanggal build, revisi DB, dan status migrasi |
| `GET /health` | Status + versi aplikasi |
| Label UI login & sidebar | `vX.Y.Z` |
| Label image OCI | `org.opencontainers.image.version`, `.revision`, `.created` |
| GHCR | Tag `x.y.z`, `x.y`, `latest` |

Contoh pemeriksaan server:

```bash
curl -fsS https://intranet.bca.local/api/v1/version | python3 -m json.tool
docker inspect --format '{{ index .Config.Labels "org.opencontainers.image.version" }}' \
  "$(docker compose --env-file .env.production -f docker-compose.prod.yml ps -q backend)"
```

# Notebooks

## `face_attendance_testing.ipynb`

Notebook untuk menguji engine **OpenCV SFace + YuNet** dan logika matching:

- warm-up/load YuNet + SFace;
- deteksi, quality gate, dan embedding **128-d**;
- distribusi kemiripan same/different, sweep threshold FAR/FRR;
- keputusan `MATCHED`/`NO_MATCH`/`AMBIGUOUS`/`NO_ENROLLED_FACES`;
- regresi margin antar-siswa (bug P0);
- benchmark latensi CPU;
- opsional uji endpoint API enroll/list/verify (default dimatikan).

### Menjalankan lewat Docker (disarankan)

Jupyter memakai image backend yang sama; model SFace/YuNet tersedia di
`/models/sface`.

```bash
# dari root repo
export JUPYTER_TOKEN="token-rahasia-anda"
docker compose --profile notebook build jupyter
docker compose --profile notebook up -d jupyter
```

Buka `http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>`. Notebook ada di folder
`notebooks/` dan source backend di-mount dari `apps/backend`. Service `jupyter`
memiliki `depends_on: backend`; gunakan `--no-deps` bila hanya ingin menjalankan
notebook tanpa backend.

Hentikan:

```bash
docker compose --profile notebook stop jupyter
```

### Menjalankan tanpa Docker

Environment harus memiliki `requirements-notebook.txt` (OpenCV, numpy,
matplotlib). Jupyter tidak termasuk dependensi repo:

```bash
# dari root repo, pada environment dengan dependensi notebook
pip install jupyterlab
jupyter lab apps/backend/notebooks/face_attendance_testing.ipynb
```

Model YuNet/SFace diunduh oleh `scripts/download_face_models.py` (atau otomatis
dari notebook jika belum ada). Model disimpan di `FACE_MODEL_ROOT/sface`.

### Sampel

Letakkan foto di `apps/backend/notebooks/samples/<nama_orang>/*.jpg`. Folder
`samples/` di-gitignore; jangan commit foto siswa atau output notebook yang
memuat data biometrik.

### API test

Ubah `RUN_API_TEST = True` hanya untuk server non-produksi. Notebook membuat
siswa sementara, mendaftarkan template (1:1), mencoba verifikasi pada sesi hari
ini bila ada, lalu membersihkan template dan menonaktifkan siswa. Kredensial
dapat diatur lewat env `ABSENSI_API_URL`, `ABSENSI_USERNAME`, `ABSENSI_PASSWORD`.

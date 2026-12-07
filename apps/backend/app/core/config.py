from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://absensi:absensi@localhost:5432/absensi"
    jwt_secret_key: str = "dev-only-change-me"
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    cors_origins: str = "http://localhost:3000"
    cookie_secure: bool = False
    media_dir: Path = Path(__file__).resolve().parents[2] / "uploads"
    # Absensi guru hanya diterima dari jaringan sekolah (daftar CIDR dipisah koma).
    school_network_cidrs: str = ""
    # IP host server di LAN (bukan IP container). Jaringan sekolah diturunkan dari
    # IP ini dengan panjang prefix di bawah, bila school_network_cidrs kosong.
    school_host_ip: str = ""
    school_host_prefix: int = 24
    require_school_network: bool = True
    # Proxy (nginx) yang headernya boleh dipercaya untuk membaca IP klien asli.
    trusted_proxy_cidrs: str = "127.0.0.0/8,::1/128,172.16.0.0/12"
    teacher_late_tolerance_minutes: int = 10
    # Toleransi menit sebelum status absensi KBM dianggap TERLAMBAT.
    student_late_tolerance_minutes: int = 10

    # E-Rapor: mode penilaian default dan batas jumlah rapor per PDF batch.
    report_grading_mode: str = "K13"
    report_batch_limit: int = 500

    # Face recognition (OpenCV SFace + YuNet). Foto wajah hanya disimpan sebagai embedding.
    face_enabled: bool = True
    # "sface" untuk produksi; "stub" hanya diizinkan pada stack E2E.
    face_engine: str = "sface"
    e2e_test_mode: bool = False
    face_model_name: str = "sface"
    face_model_root: str = "/models"
    face_det_size: int = 640
    # Foto grup butuh resolusi lebih tinggi agar wajah tidak terlalu kecil.
    face_bulk_det_size: int = 1280
    face_min_bbox: int = 80
    face_bulk_min_bbox: int = 64
    face_min_det_score: float = 0.5
    face_max_yaw: float = 30.0
    face_max_roll: float = 25.0
    face_max_pitch: float = 25.0
    face_min_sharpness: float = 60.0
    # Foto profil/enrollment sering berasal dari sumber kecil/terkompresi.
    # Ambang enrollment lebih longgar; verifikasi tetap memakai face_min_sharpness.
    face_enroll_min_sharpness: float = 8.0
    face_bulk_min_sharpness: float = 30.0
    face_min_brightness: float = 40.0
    # SFace cosine: kalibrasi ulang dengan data lapangan; contoh OpenCV ±0.363.
    face_match_threshold: float = 0.4
    face_match_margin: float = 0.05
    face_dedup_similarity: float = 0.99
    face_max_templates_per_student: int = 5
    face_enroll_max_files: int = 5
    face_upload_max_bytes: int = 5 * 1024 * 1024
    face_bulk_max_faces: int = 25
    # Frame realtime uji: kecil dan cepat, maksimum dua wajah diproses.
    face_test_realtime_max_faces: int = 2
    face_test_realtime_det_size: int = 640
    # Scan absensi kelas: frame kecil, maksimum tiga wajah per frame.
    face_attendance_scan_det_size: int = 640
    face_attendance_scan_max_faces: int = 3
    face_bulk_recommended_group: int = 10
    face_inference_concurrency: int = 2
    face_ort_intra_op_threads: int = 1
    # False = pindai exact (MIN per siswa) tanpa top-k HNSW, untuk kalibrasi.
    face_use_vector_index: bool = True
    # Coba rotasi 90/180/270 bila detektor tidak menemukan wajah (browser capture).
    face_detect_rotation_fallback: bool = True
    face_warmup_on_startup: bool = True
    face_embedding_dim: int = 128

    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=False, extra="ignore"
    )

    @property
    def school_network_list(self) -> list[str]:
        return [c.strip() for c in self.school_network_cidrs.split(",") if c.strip()]

    @property
    def trusted_proxy_list(self) -> list[str]:
        return [c.strip() for c in self.trusted_proxy_cidrs.split(",") if c.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()

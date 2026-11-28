"""Membuat diagram penelitian dengan Pillow (tanpa dependensi graphviz)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1] / "assets"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

NAVY = "#16213b"
BLUE = "#315efb"
LIGHT = "#eef3ff"
GREEN = "#0f9f6e"
AMBER = "#c47b08"
RED = "#c0392b"
GREY = "#64748b"
WHITE = "#ffffff"
BG = "#f8fafc"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


def rounded(draw, box, fill, outline, radius=18, width=3):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def center_text(draw, box, text, size=26, bold=True, color=NAVY, line_gap=6):
    x1, y1, x2, y2 = box
    f = font(size, bold)
    lines = str(text).split("\n")
    heights = [draw.textbbox((0, 0), line, font=f)[3] for line in lines]
    total = sum(heights) + line_gap * (len(lines) - 1)
    y = y1 + (y2 - y1 - total) / 2
    for line, height in zip(lines, heights):
        w = draw.textbbox((0, 0), line, font=f)[2]
        draw.text((x1 + (x2 - x1 - w) / 2, y), line, font=f, fill=color)
        y += height + line_gap


def arrow(draw, start, end, color=BLUE, width=5):
    draw.line([start, end], fill=color, width=width)
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length = max((dx * dx + dy * dy) ** 0.5, 1)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    head = 16
    base = (x2 - ux * head, y2 - uy * head)
    draw.polygon(
        [
            (x2, y2),
            (base[0] + px * head * 0.55, base[1] + py * head * 0.55),
            (base[0] - px * head * 0.55, base[1] - py * head * 0.55),
        ],
        fill=color,
    )


def canvas(width=1600, height=900):
    image = Image.new("RGB", (width, height), BG)
    return image, ImageDraw.Draw(image)


def title(draw, text, width):
    draw.text((60, 34), text, font=font(36, True), fill=NAVY)
    draw.line([(60, 88), (width - 60, 88)], fill="#cbd5e1", width=2)


def save(image, name):
    BASE.mkdir(parents=True, exist_ok=True)
    path = BASE / name
    image.save(path, "PNG", dpi=(200, 200))
    print(path)


def figure_architecture():
    image, d = canvas(1700, 940)
    title(d, "Arsitektur Sistem Absensi Siswa", 1700)
    boxes = {
        "client": (70, 150, 430, 390),
        "nginx": (560, 150, 900, 390),
        "frontend": (1030, 130, 1600, 300),
        "backend": (1030, 360, 1600, 580),
        "db": (1030, 650, 1600, 850),
        "models": (560, 470, 900, 710),
        "storage": (560, 760, 900, 880),
    }
    rounded(d, boxes["client"], WHITE, BLUE)
    center_text(d, boxes["client"], "Browser Guru/Admin\n(HP/tablet/laptop)", 26)
    rounded(d, boxes["nginx"], LIGHT, NAVY)
    center_text(d, boxes["nginx"], "nginx\nreverse proxy + static", 25)
    rounded(d, boxes["frontend"], WHITE, GREEN)
    center_text(d, boxes["frontend"], "Next.js Pages Router\nReact + TanStack Query", 25)
    rounded(d, boxes["backend"], WHITE, BLUE)
    center_text(d, boxes["backend"], "FastAPI\nREST /api/v1\nJWT + RBAC", 25)
    rounded(d, boxes["db"], WHITE, AMBER)
    center_text(d, boxes["db"], "PostgreSQL 16\n+ pgvector (HNSW)", 25)
    rounded(d, boxes["models"], WHITE, GREY)
    center_text(d, boxes["models"], "Model ONNX\nYuNet + SFace 128-d", 24)
    rounded(d, boxes["storage"], WHITE, GREY)
    center_text(d, boxes["storage"], "Volume foto siswa\n(auth-protected)", 23)

    arrow(d, (430, 250), (560, 250))
    arrow(d, (900, 210), (1030, 210))
    arrow(d, (900, 300), (1030, 430))
    arrow(d, (1315, 580), (1315, 650))
    arrow(d, (1030, 520), (900, 560))
    arrow(d, (760, 710), (760, 760))

    labels = [
        ((450, 218), "HTTPS", 20),
        ((905, 185), "/", 20),
        ((905, 330), "/api/v1", 20),
        ((1330, 610), "SQL / cosine", 18),
        ((905, 505), "inferensi", 18),
        ((770, 730), "file", 18),
    ]
    for (x, y), text, size in labels:
        d.text((x, y), text, font=font(size, False), fill=GREY)
    save(image, "fig_arsitektur.png")


def figure_pipeline():
    image, d = canvas(1900, 760)
    title(d, "Pipeline Verifikasi Wajah", 1900)
    steps = [
        ("Input\nfoto/frame", "JPEG/PNG/WebP\n<= 5 MB"),
        ("Decode\nEXIF + RGB", "validasi format\nmaks 20 MP"),
        ("Deteksi\nYuNet", "bbox + 5 landmark\nconfidence >= 0,5"),
        ("Quality\ngate", "pose, blur,\ncahaya, bbox"),
        ("Align +\nSFace", "128-d\nL2 norm"),
        ("Matching\npgvector", "cosine distance\nMIN per siswa"),
        ("Keputusan", "threshold 0,4\nmargin 0,05"),
    ]
    x = 50
    y = 230
    w, h, gap = 230, 250, 28
    colors = [BLUE, BLUE, GREEN, AMBER, GREEN, NAVY, RED]
    for index, (head, sub) in enumerate(steps):
        box = (x, y, x + w, y + h)
        rounded(d, box, WHITE, colors[index])
        d.text((x + 18, y + 26), head, font=font(27, True), fill=NAVY, spacing=4)
        d.multiline_text(
            (x + 18, y + 130), sub, font=font(19, False), fill=GREY, spacing=8
        )
        if index < len(steps) - 1:
            arrow(d, (x + w + 4, y + h / 2), (x + w + gap - 6, y + h / 2))
        x += w + gap
    d.text(
        (55, 560),
        "Kegagalan di tahap mana pun dikembalikan sebagai 422 dengan kode FACE_*; "
        "engine tidak siap -> 503 FACE_ENGINE_UNAVAILABLE.",
        font=font(21, False),
        fill=GREY,
    )
    save(image, "fig_pipeline_wajah.png")


def figure_state():
    image, d = canvas(1500, 760)
    title(d, "State Machine Sesi Absensi KBM", 1500)
    boxes = {
        "none": (80, 240, 430, 450),
        "open": (560, 240, 950, 450),
        "closed": (1080, 240, 1430, 450),
    }
    rounded(d, boxes["none"], WHITE, GREY)
    center_text(d, boxes["none"], "Belum ada sesi\n(schedule, date)", 24)
    rounded(d, boxes["open"], LIGHT, GREEN)
    center_text(d, boxes["open"], "DIBUKA\nopened_by, opened_at", 25)
    rounded(d, boxes["closed"], WHITE, RED)
    center_text(d, boxes["closed"], "DITUTUP\nclosed_by, closed_at", 25)
    arrow(d, (430, 320), (560, 320), GREEN)
    d.text((445, 285), "open", font=font(21, True), fill=GREEN)
    arrow(d, (950, 320), (1080, 320), RED)
    d.text((965, 285), "close", font=font(21, True), fill=RED)
    d.line([(1210, 450), (1210, 560), (755, 560), (755, 450)], fill=BLUE, width=4)
    arrow(d, (790, 560), (755, 455), BLUE)
    d.text((930, 575), "buka kembali (idempotent)", font=font(20, True), fill=BLUE)
    d.text(
        (80, 620),
        "Record hanya diterima saat sesi terbuka dan session_date = hari ini (Asia/Makassar).",
        font=font(21, False),
        fill=GREY,
    )
    save(image, "fig_state_sesi.png")


def figure_erd():
    image, d = canvas(1700, 1080)
    title(d, "ERD Ringkas (Entitas Inti)", 1700)
    tables = {
        "users": (60, 140, 430, 300, "id, username, role\nfull_name, is_active"),
        "teachers": (520, 140, 880, 300, "id, user_id, nip\nis_active"),
        "subjects": (970, 140, 1330, 300, "id, code, name\nis_active"),
        "rombels": (60, 380, 430, 560, "id, name\nacademic_year_id"),
        "students": (520, 380, 880, 560, "id, nisn, full_name\nrombel_id, photo_url"),
        "schedule_events": (970, 380, 1390, 600, "id, event_type, title\nrombel_id, subject_id\nteacher_id, day/date"),
        "student_faces": (60, 660, 430, 860, "id, student_id\nvector(128), hash"),
        "attendance_sessions": (520, 660, 940, 860, "id, schedule_event_id\nsession_date, closed_at"),
        "daily_attendances": (1010, 660, 1470, 880, "id, student_id\nschedule_event_id, date\nstatus, source, similarity"),
        "face_audit_logs": (60, 920, 430, 1040, "id, student_id, action\nactor_id, detail"),
    }
    for name, (x1, y1, x2, y2, cols) in tables.items():
        rounded(d, (x1, y1, x2, y2), WHITE, BLUE)
        d.rectangle((x1, y1, x2, y1 + 42), fill=NAVY)
        d.text((x1 + 14, y1 + 9), name, font=font(22, True), fill=WHITE)
        d.multiline_text((x1 + 14, y1 + 58), cols, font=font(18, False), fill=GREY, spacing=7)
    # relations
    arrow(d, (430, 220), (520, 220), GREY)
    arrow(d, (880, 220), (970, 220), GREY)
    arrow(d, (670, 300), (670, 380), GREY)
    arrow(d, (430, 470), (520, 470), GREY)
    arrow(d, (880, 470), (970, 470), GREY)
    arrow(d, (245, 560), (245, 660), GREY)
    arrow(d, (880, 560), (700, 660), GREY)
    arrow(d, (940, 760), (1010, 760), GREY)
    arrow(d, (245, 860), (245, 920), GREY)
    d.text(
        (1010, 930),
        "Tabel lain: academic_years, teacher_subjects, exam_periods,\nschedule_event_rombels, schedule_breaks, attendance_configs,\nteacher_attendances, event_attendances.",
        font=font(18, False),
        fill=GREY,
        spacing=6,
    )
    save(image, "fig_erd.png")


def figure_research_flow():
    image, d = canvas(1700, 820)
    title(d, "Alur Penelitian (Prototype + Evaluasi)", 1700)
    steps = [
        ("1. Analisis\nkebutuhan", "observasi,\nwawancara, dokumen"),
        ("2. Perancangan", "use case, ERD,\nAPI, UI mobile-first"),
        ("3. Implementasi\nprototype", "FastAPI, Next.js,\npgvector, SFace"),
        ("4. Pengujian", "black-box, akurasi,\nusability, keamanan"),
        ("5. Evaluasi &\nperbaikan", "analisis, revisi,\nkesimpulan"),
    ]
    x = 55
    y = 250
    w, h, gap = 300, 250, 35
    for index, (head, sub) in enumerate(steps):
        rounded(d, (x, y, x + w, y + h), WHITE, BLUE)
        d.text((x + 18, y + 28), head, font=font(25, True), fill=NAVY, spacing=5)
        d.multiline_text((x + 18, y + 145), sub, font=font(19, False), fill=GREY, spacing=7)
        if index < len(steps) - 1:
            arrow(d, (x + w + 4, y + h / 2), (x + w + gap - 6, y + h / 2))
        x += w + gap
    d.text(
        (55, 575),
        "Siklus prototype dapat berulang; setiap iterasi menghasilkan bukti uji dan catatan revisi.",
        font=font(21, False),
        fill=GREY,
    )
    save(image, "fig_alur_penelitian.png")


def figure_deployment():
    image, d = canvas(1600, 980)
    title(d, "Topologi Deployment Docker Compose", 1600)
    rounded(d, (50, 140, 1550, 920), "#ffffff", "#cbd5e1", radius=24, width=2)
    d.text((80, 165), "Host intranet sekolah", font=font(24, True), fill=GREY)
    rounded(d, (120, 230, 470, 420), WHITE, BLUE)
    center_text(d, (120, 230, 470, 420), "nginx\n:80 / :443", 26)
    rounded(d, (590, 230, 980, 420), WHITE, GREEN)
    center_text(d, (590, 230, 980, 420), "frontend\nNext.js :3000", 26)
    rounded(d, (1090, 230, 1480, 420), WHITE, BLUE)
    center_text(d, (1090, 230, 1480, 420), "backend\nFastAPI :8000", 26)
    rounded(d, (590, 600, 980, 800), WHITE, AMBER)
    center_text(d, (590, 600, 980, 800), "db\npgvector:pg16", 26)
    rounded(d, (1090, 600, 1480, 800), WHITE, GREY)
    center_text(d, (1090, 600, 1480, 800), "jupyter\n(profile notebook)", 24)
    arrow(d, (470, 325), (590, 325))
    arrow(d, (980, 325), (1090, 325))
    arrow(d, (1250, 420), (1250, 520), AMBER)
    d.line([(1250, 520), (785, 520), (785, 600)], fill=AMBER, width=5)
    arrow(d, (785, 520), (785, 605), AMBER)
    d.text((500, 470), "jaringan database internal", font=font(19, False), fill=AMBER)
    d.text((1100, 840), "volume: postgres_data, student_photos", font=font(18, False), fill=GREY)
    save(image, "fig_deployment.png")


if __name__ == "__main__":
    figure_architecture()
    figure_pipeline()
    figure_state()
    figure_erd()
    figure_research_flow()
    figure_deployment()

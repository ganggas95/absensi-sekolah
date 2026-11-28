# ABSTRAK

Penelitian ini membahas perancangan dan pembangunan sistem informasi absensi siswa berbasis web mobile untuk SMPI Bina Cendekia Aqwam. Sistem yang dikembangkan tidak hanya mencatat kehadiran harian, tetapi juga mengelola sesi Kegiatan Belajar Mengajar (KBM), jadwal mingguan, absensi guru, absensi ujian, kartu pelajar, serta laporan dalam format PDF dan Excel. Fitur yang menjadi fokus adalah verifikasi wajah menggunakan detektor YuNet dan pengenal SFace 128 dimensi dari OpenCV, dengan penyimpanan template berupa embedding pada PostgreSQL dan pgvector. Sistem dibangun dengan FastAPI, Next.js Pages Router, React, TypeScript, TanStack Query, dan Tailwind CSS, lalu dijalankan dalam lingkungan Docker Compose di jaringan intranet sekolah.

Dokumen ini menyediakan tiga kontribusi utama bagi penyusunan skripsi. Pertama, inventaris fitur, algoritma, dan tech stack yang diturunkan langsung dari kode dan konfigurasi pada snapshot penelitian, bukan dari klaim dokumentasi yang belum terverifikasi. Kedua, rancangan data penelitian yang mencakup kebutuhan fungsional dan non-fungsional, skenario uji black-box, protokol eksperimen akurasi wajah (FAR, FRR, EER), instrumen System Usability Scale, serta template hasil. Ketiga, rekomendasi judul skripsi dan daftar buku referensi yang disusun dengan memperhatikan peraturan akademik yang berlaku di Indonesia, termasuk Permendiktisaintek Nomor 39 Tahun 2025, UU Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi, dan kaidah EYD V.

Kata kunci: absensi siswa, verifikasi wajah, YuNet, SFace, pgvector, FastAPI, Next.js, penelitian dan pengembangan.

# KATA PENGANTAR

Puji syukur penulis panjatkan kepada Tuhan Yang Maha Esa karena atas rahmat-Nya dokumen penelitian ini dapat disusun. Dokumen ini dibuat sebagai bagian dari penyusunan skripsi pada program studi [[Program Studi]], Fakultas [[Fakultas]], [[Nama Universitas]]. Objek penelitian adalah sistem absensi siswa SMPI Bina Cendekia Aqwam yang telah dikembangkan sebagai prototipe perangkat lunak.

Dokumen ini tidak dimaksudkan sebagai naskah skripsi final. Struktur dan isinya disiapkan sebagai bahan kerja yang dapat disesuaikan dengan pedoman penulisan skripsi yang berlaku di perguruan tinggi penulis. Beberapa bagian, seperti identitas penulis, nama pembimbing, format halaman judul, dan hasil pengujian empiris, sengaja dibiarkan sebagai placeholder atau template agar tidak menimbulkan klaim yang belum terbukti. Setiap angka yang berasal dari kode atau konfigurasi diberi label sumber, sedangkan angka yang masih harus diukur diberi label “belum diukur”.

Penulis menyampaikan terima kasih kepada dosen pembimbing, pihak sekolah, guru, tenaga administrasi, serta semua pihak yang telah membantu proses pengembangan dan pengujian sistem. Penulis juga menyadari bahwa dokumen ini masih memiliki keterbatasan. Oleh karena itu, kritik dan saran yang membangun sangat diharapkan untuk perbaikan pada tahap selanjutnya.

[[Kota]], [[Bulan]] 2026

[[Nama Mahasiswa]]

# DAFTAR TABEL

{{LIST_TABLES}}

# DAFTAR GAMBAR

{{LIST_FIGURES}}

# DAFTAR SINGKATAN

{{GLOSSARY}}

# CATATAN PENGGUNAAN DOKUMEN

Dokumen ini disusun untuk dua kebutuhan sekaligus: (a) sebagai draf naskah skripsi, dan (b) sebagai berkas data penelitian yang dapat diperiksa ulang. Karena itu, pembaca akan menemukan tabel inventaris yang lebih rinci daripada naskah skripsi pada umumnya. Tabel inventaris lengkap ditempatkan di lampiran agar badan naskah tetap terbaca.

Tiga aturan penggunaan dokumen perlu diperhatikan:

1. **Placeholder.** Teks yang diberi sorotan kuning, misalnya [[Nama Universitas]], wajib diganti sebelum dokumen diserahkan. Placeholder tidak boleh dibiarkan di naskah final.
2. **Status data.** Setiap tabel memakai status “terimplementasi”, “dokumentasi internal”, atau “belum diukur”. Angka “belum diukur” hanya boleh diisi setelah peneliti melakukan pengujian dan menyimpan bukti.
3. **Sitasi.** Daftar pustaka disusun dalam gaya APA 7. Jika kampus mewajibkan gaya lain, seluruh sitasi dan daftar pustaka harus dikonversi secara konsisten, bukan dicampur.

Dokumen ini juga memuat temuan “documentation drift”, yaitu perbedaan antara klaim pada dokumentasi internal dan kondisi kode aktual. Temuan tersebut bukan untuk mencari kesalahan, melainkan untuk memastikan bahwa naskah skripsi melaporkan sistem apa adanya. Rincian temuan ada pada Lampiran I.

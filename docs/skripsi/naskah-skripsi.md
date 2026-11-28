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

# BAB I PENDAHULUAN

## 1.1 Latar Belakang

Kehadiran siswa merupakan salah satu indikator penting dalam penyelenggaraan pendidikan. Kehadiran tidak hanya berkaitan dengan pemenuhan administrasi, tetapi juga dengan kesempatan siswa mengikuti pembelajaran, keterlibatan guru dalam mengelola kelas, dan bahan evaluasi bagi sekolah. Di sisi lain, pencatatan kehadiran yang dilakukan secara manual memiliki beberapa kelemahan: rentan salah tulis, sulit direkap, memakan waktu di awal pembelajaran, dan sering tidak memiliki jejak audit yang memadai ketika terjadi sengketa data. Ketika pencatatan dilakukan pada banyak kelas dan banyak mata pelajaran, kebutuhan akan sistem yang konsisten menjadi semakin besar.

Sistem informasi absensi berupaya menjawab kebutuhan tersebut dengan menyimpan data kehadiran secara terstruktur, menyediakan rekap otomatis, dan membatasi akses berdasarkan peran pengguna. Namun, sistem absensi sekolah tidak dapat diperlakukan sebagai aplikasi tunggal yang sederhana. Di dalamnya terdapat entitas tahun ajaran, rombongan belajar, mata pelajaran, guru, jadwal, sesi pembelajaran, serta berbagai jenis kehadiran seperti kehadiran siswa, kehadiran guru, dan kehadiran ujian. Masing-masing entitas memiliki aturan bisnis yang berbeda. Sebagai contoh, seorang siswa dapat tercatat pada beberapa mata pelajaran dalam satu hari, sehingga data kehadiran tidak semestinya disimpan hanya berdasarkan pasangan siswa dan tanggal. Tanpa pemodelan yang tepat, dua guru yang mengajar rombel yang sama pada hari yang sama berpotensi saling menimpa data.

Perkembangan teknologi pengenalan wajah membuka peluang untuk mengurangi ketergantungan pada kartu identitas atau input manual. Wajah adalah atribut yang melekat pada seseorang dan relatif sulit dipinjamkan, sehingga dalam batas tertentu dapat digunakan sebagai faktor verifikasi kehadiran. Meskipun demikian, pengenalan wajah bukan teknologi yang bebas risiko. Kualitas citra, pencahayaan, posisi kepala, jarak kamera, aksesori seperti kacamata atau hijab, serta perbedaan karakteristik wajah dapat memengaruhi akurasi. Selain itu, data wajah termasuk data biometrik yang bersifat spesifik dan data anak, sehingga penggunaannya tunduk pada prinsip pelindungan data pribadi sebagaimana diatur dalam Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi.

Dari sisi rekayasa perangkat lunak, pengenalan wajah dapat dipandang sebagai pipeline yang terdiri atas akuisisi citra, deteksi wajah, penyelarasan, ekstraksi representasi (embedding), dan pencocokan. Setiap tahap memiliki sumber galat dan konsekuensi biaya komputasi. Detektor wajah yang terlalu berat dapat memperlambat respons, sedangkan detektor yang terlalu ringan dapat gagal menemukan wajah pada foto grup. Pengenal wajah yang menghasilkan embedding berdimensi besar meningkatkan kebutuhan penyimpanan dan komputasi, sedangkan embedding yang terlalu kecil dapat menurunkan daya pisah. Oleh karena itu, pemilihan model dan parameter perlu disesuaikan dengan konteks penggunaan: perangkat kelas, jaringan intranet sekolah, dan kebutuhan respons yang interaktif.

Pada konteks sekolah menengah pertama, penggunaan perangkat pribadi guru dan kamera ponsel lebih realistis daripada pemasangan kamera khusus di setiap ruang kelas. Pendekatan web mobile memungkinkan guru membuka aplikasi melalui peramban ponsel, memindai kartu atau wajah siswa, dan mengirim hasilnya ke server tanpa memasang aplikasi native. Pendekatan ini juga memudahkan pemeliharaan karena antarmuka dan logika bisnis dapat diperbarui di server. Namun, pendekatan berbasis peramban membawa keterbatasan tersendiri, antara lain kebutuhan HTTPS untuk akses kamera, variasi kemampuan perangkat, serta ketergantungan pada kualitas jaringan.

SMPI Bina Cendekia Aqwam merupakan sekolah yang menjadi objek studi. Kebutuhan sekolah mencakup absensi siswa pada sesi KBM, absensi guru, absensi ujian, pengelolaan jadwal, kartu pelajar, dan laporan. Prototipe sistem yang dikembangkan pada penelitian ini menggunakan FastAPI sebagai kerangka backend, Next.js dengan Pages Router sebagai kerangka frontend, PostgreSQL dengan ekstensi pgvector sebagai basis data, serta OpenCV dengan model YuNet dan SFace untuk verifikasi wajah. Pemilihan YuNet didasarkan pada karakteristiknya sebagai detektor wajah ringan yang dirancang untuk aplikasi waktu nyata, sedangkan SFace dipilih karena menyediakan embedding 128 dimensi yang relatif ringkas dan dapat dijalankan pada CPU.

Penelitian ini tidak berangkat dari nol. Repositori proyek telah memiliki sejumlah modul yang berfungsi, migrasi basis data, pengujian backend, dan pengujian end-to-end. Namun, dokumentasi yang ada belum sepenuhnya konsisten dengan implementasi. Beberapa dokumen menyebut teknologi yang tidak lagi dipakai, beberapa status fitur sudah usang, dan sebagian klaim kinerja belum diukur ulang. Kondisi ini menimbulkan pertanyaan penelitian yang khas dalam rekayasa perangkat lunak: sejauh mana sistem yang dibangun benar-benar memenuhi kebutuhan, bagaimana algoritma verifikasi wajah bekerja pada data kelas, dan bagaimana kualitas perangkat lunak dinilai secara fungsional, kegunaan, serta privasi.

Dengan latar belakang tersebut, penelitian ini diarahkan pada perancangan dan pembangunan sistem informasi absensi siswa berbasis web mobile dengan verifikasi wajah, sekaligus evaluasi kinerjanya. Fokus evaluasi tidak hanya pada akurasi pengenalan wajah, tetapi juga pada kelayakan fungsional, kegunaan bagi guru, dan kepatuhan terhadap prinsip pelindungan data pribadi. Pendekatan ini diharapkan menghasilkan kontribusi yang seimbang antara artefak perangkat lunak dan bukti empiris yang dapat dipertanggungjawabkan secara akademik.

## 1.2 Identifikasi Masalah

Berdasarkan latar belakang tersebut, masalah yang dapat diidentifikasi adalah sebagai berikut.

1. Pencatatan kehadiran manual di sekolah rawan kesalahan, memakan waktu, dan menyulitkan rekap lintas jadwal, kelas, dan mata pelajaran.
2. Data kehadiran siswa berpotensi tercampur antar sesi KBM apabila sistem hanya menyimpan pasangan siswa dan tanggal, tanpa memisahkan sesi berdasarkan jadwal.
3. Ketergantungan pada kartu atau input NISN membuat proses absensi rentan terhadap kartu tertinggal, kartu dipinjamkan, atau antrean di awal pembelajaran.
4. Verifikasi wajah berpotensi mempercepat absensi, tetapi akurasi dan latensinya dipengaruhi oleh kualitas citra, pose, pencahayaan, dan karakteristik perangkat.
5. Penggunaan data biometrik siswa menimbulkan kewajiban privasi dan keamanan yang harus dipenuhi sejak tahap perancangan, bukan setelah sistem berjalan.
6. Dokumentasi teknis yang ada belum sepenuhnya selaras dengan implementasi, sehingga klaim fitur dan kinerja perlu diverifikasi ulang sebelum dijadikan dasar penilaian.

## 1.3 Rumusan Masalah

Rumusan masalah penelitian ini adalah sebagai berikut.

1. Bagaimana merancang dan membangun sistem informasi absensi siswa berbasis web mobile yang mampu mengelola sesi KBM, absensi siswa, absensi guru, absensi ujian, kartu pelajar, dan laporan?
2. Bagaimana menerapkan verifikasi wajah dengan YuNet dan SFace pada sistem tersebut, termasuk pengelolaan template, pembatasan kandidat, dan mekanisme konfirmasi sebelum pencatatan?
3. Bagaimana kinerja verifikasi wajah yang diukur melalui akurasi, FAR, FRR, EER, dan latensi pada data kelas yang dikumpulkan secara terkendali?
4. Bagaimana kualitas perangkat lunak dinilai dari aspek fungsional, kegunaan (usability), keamanan, dan privasi data biometrik?
5. Bagaimana hasil evaluasi tersebut dapat digunakan untuk merumuskan perbaikan sistem dan rekomendasi pengembangan lanjutan?

## 1.4 Tujuan Penelitian

Tujuan penelitian ini adalah:

1. Menghasilkan rancangan dan prototipe sistem informasi absensi siswa berbasis web mobile yang sesuai dengan kebutuhan SMPI Bina Cendekia Aqwam.
2. Mengimplementasikan pipeline verifikasi wajah YuNet–SFace yang terintegrasi dengan sesi absensi KBM dan pembatasan kandidat berdasarkan rombel.
3. Mengukur dan menganalisis kinerja verifikasi wajah pada kondisi kelas, meliputi akurasi, FAR, FRR, EER, dan latensi.
4. Mengevaluasi kualitas perangkat lunak dari aspek fungsional, usability, keamanan, dan privasi.
5. Merumuskan rekomendasi perbaikan dan pengembangan lanjutan berdasarkan hasil evaluasi.

## 1.5 Batasan Penelitian

Agar penelitian terarah, batasan berikut ditetapkan.

1. Objek penelitian adalah SMPI Bina Cendekia Aqwam dan prototipe sistem yang dikembangkan pada repositori proyek.
2. Cakupan fitur yang dievaluasi adalah fitur yang terimplementasi pada snapshot penelitian: autentikasi, master data, jadwal, sesi absensi KBM, absensi wajah, absensi guru, absensi ujian, kartu, laporan, dan dashboard. Aplikasi mobile native, Computer Based Test (CBT), liveness/anti-spoofing, dan mode offline tidak termasuk implementasi snapshot dan hanya dibahas sebagai rencana.
3. Verifikasi wajah menggunakan model YuNet dan SFace yang tersedia melalui OpenCV. Penelitian tidak melatih ulang model dan tidak membandingkan seluruh model pengenalan wajah yang ada.
4. Pengukuran akurasi dilakukan pada data yang dikumpulkan dengan persetujuan, dalam kondisi pencahayaan, jarak, dan aksesori yang terkendali. Hasil tidak digeneralisasi ke seluruh populasi siswa Indonesia.
5. Pengujian usability melibatkan guru dan/atau admin sebagai pengguna utama. Siswa tidak menjadi responden usability karena interaksi utama dilakukan oleh guru.
6. Aspek hukum yang dibahas terbatas pada prinsip pelindungan data pribadi dan etika penelitian; penelitian tidak memberikan nasihat hukum.
7. Format halaman, sistematika, dan gaya sitasi mengikuti APA 7 sebagai default, lalu disesuaikan dengan pedoman kampus.

## 1.6 Manfaat Penelitian

### 1.6.1 Manfaat Teoretis

Penelitian ini diharapkan memperkaya kajian tentang penerapan pengenalan wajah pada sistem informasi sekolah, khususnya dalam hal integrasi pipeline visi komputer dengan aturan bisnis absensi berbasis sesi. Penelitian juga menyumbangkan contoh evaluasi yang menggabungkan metrik akurasi biometrik dengan metrik kualitas perangkat lunak dan usability, sehingga tidak berhenti pada klaim “sistem berhasil dibuat”.

### 1.6.2 Manfaat Praktis

Bagi sekolah, penelitian ini menghasilkan prototipe yang dapat digunakan untuk mencatat kehadiran siswa dan guru secara lebih terstruktur, mempercepat rekap, serta menyediakan kartu pelajar dan kartu ujian. Bagi guru, sistem diharapkan mengurangi waktu absensi dan menyediakan mekanisme koreksi sebelum data disimpan. Bagi pengembang, dokumen ini menyediakan peta fitur, algoritma, tech stack, dan skenario pengujian yang dapat digunakan sebagai basis pemeliharaan. Bagi peneliti lain, dokumen ini menyediakan protokol evaluasi dan daftar referensi yang dapat direplikasi.

## 1.7 Sistematika Penulisan

Skripsi ini disusun dalam lima bab. Bab I memaparkan latar belakang, identifikasi masalah, rumusan masalah, tujuan, batasan, manfaat, dan sistematika penulisan. Bab II menyajikan tinjauan pustaka tentang sistem informasi absensi, biometrik wajah, YuNet, SFace, cosine similarity, pgvector, arsitektur web, keamanan, privasi, metode pengembangan, dan pengujian, serta penelitian terdahulu. Bab III menjelaskan metodologi penelitian, mulai dari jenis penelitian, subjek, teknik pengumpulan data, instrumen, prosedur pengembangan, perancangan, pengujian, analisis data, hingga etika penelitian. Bab IV menyajikan hasil dan pembahasan, meliputi gambaran objek, analisis kebutuhan, arsitektur, data model, API, implementasi fitur, implementasi algoritma, hasil pengujian, pembahasan, dan keterbatasan. Bab V berisi kesimpulan dan saran. Daftar pustaka dan lampiran ditempatkan setelah Bab V.

# BAB II TINJAUAN PUSTAKA

## 2.1 Sistem Informasi Absensi

Sistem informasi adalah kombinasi terorganisasi dari manusia, perangkat keras, perangkat lunak, jaringan, data, dan prosedur yang mengumpulkan, mengolah, menyimpan, dan menyebarkan informasi untuk mendukung pengambilan keputusan (Kadir, 2014; Jogiyanto, 2005). Dalam konteks sekolah, sistem informasi absensi merupakan bagian dari sistem informasi manajemen pendidikan yang menangani pencatatan kehadiran, rekap, dan pelaporan. Sistem semacam ini memiliki nilai bukan hanya sebagai arsip, tetapi juga sebagai alat kontrol proses pembelajaran dan dasar intervensi bagi siswa yang sering tidak hadir.

Secara fungsional, sistem absensi sekolah memiliki beberapa kebutuhan khas. Pertama, identitas siswa harus unik dan stabil, misalnya melalui nomor induk atau UUID internal. Kedua, kehadiran harus dikaitkan dengan konteks waktu dan kegiatan, bukan hanya tanggal. Ketiga, status kehadiran perlu memiliki makna yang konsisten, misalnya hadir, terlambat, izin, sakit, dan alpa. Keempat, perubahan data harus dapat diaudit, terutama bila menyangkut biometrik atau koreksi status. Kelima, laporan harus dapat difilter berdasarkan rentang tanggal, kelas, siswa, mata pelajaran, dan jenis kegiatan.

Sistem absensi modern juga dituntut mendukung lebih dari satu peran. Admin mengelola data induk dan konfigurasi, guru mencatat kehadiran pada kelas yang diampu, sedangkan pimpinan sekolah memantau rekap. Perbedaan peran ini menuntut kontrol akses yang tegas. Tanpa kontrol akses, seorang guru dapat mengubah data kelas lain, atau data siswa dapat dilihat oleh pihak yang tidak berwenang. Oleh karena itu, sistem absensi bukan sekadar formulir digital, melainkan sistem multi-pengguna yang memerlukan autentikasi, otorisasi, dan audit.

Dalam penelitian ini, sistem absensi diperlakukan sebagai artefak rekayasa perangkat lunak yang harus dievaluasi secara menyeluruh. Evaluasi tidak cukup dengan menunjukkan bahwa aplikasi dapat dibuka, tetapi harus mencakup ketepatan aturan bisnis, konsistensi data, keamanan akses, kegunaan bagi guru, dan kepatuhan privasi. Pendekatan ini sejalan dengan model kualitas produk perangkat lunak ISO/IEC 25010:2023 yang mencakup karakteristik fungsionalitas, kinerja, kompatibilitas, kegunaan, reliabilitas, keamanan, pemeliharaan, dan portabilitas.

## 2.2 Sesi KBM dan Kehadiran Kontekstual

Salah satu persoalan desain yang sering muncul pada sistem absensi sekolah adalah pencampuran data antarjadwal. Bila tabel kehadiran hanya memiliki kunci unik pasangan siswa dan tanggal, maka seorang siswa hanya dapat dicatat sekali dalam sehari. Padahal, dalam satu hari siswa dapat mengikuti beberapa mata pelajaran dengan guru yang berbeda. Sebaliknya, bila kehadiran hanya dikaitkan pada jadwal tanpa tanggal, data antarpekan akan bercampur. Oleh karena itu, kehadiran perlu dimodelkan sebagai peristiwa yang terikat pada tiga dimensi: siswa, jadwal, dan tanggal.

Sesi KBM adalah konteks yang mempersatukan ketiga dimensi tersebut. Satu sesi mewakili satu jadwal pada satu tanggal. Sesi memiliki pembuka, waktu buka, penutup, dan waktu tutup. Dengan model ini, dua guru yang mengajar rombel yang sama pada hari yang sama memiliki sesi yang berbeda, sehingga data tidak saling menimpa. Sesi juga menjadi dasar untuk menolak pencatatan setelah sesi ditutup, serta untuk menampilkan riwayat yang hanya relevan dengan sesi tersebut.

Sesi KBM memperkenalkan state machine sederhana: belum ada sesi, sesi dibuka, dan sesi ditutup. Operasi buka sesi bersifat idempotent, artinya permintaan berulang tidak membuat sesi ganda. Operasi tutup sesi juga idempotent. Sesi yang telah ditutup dapat dibuka kembali untuk koreksi, tetapi pencatatan baru tetap ditolak selama sesi tertutup. State machine ini penting karena aplikasi web dapat mengalami refresh, koneksi terputus, atau pengguna membuka halaman yang sama dari perangkat lain.

Gambar 2.1 berikut menggambarkan state machine sesi absensi yang diimplementasikan pada sistem.

![Gambar 2.1 State machine sesi absensi KBM](assets/fig_state_sesi.png)

Selain sesi, sistem perlu menangani keterlambatan. Keterlambatan tidak dapat dihitung hanya dari jam dinding, karena setiap jadwal memiliki jam mulai yang berbeda. Pada sistem ini, status terlambat dihitung dari waktu server dibandingkan dengan jam mulai jadwal ditambah toleransi. Waktu server digunakan agar perubahan jam perangkat tidak dapat dimanipulasi. Zona waktu yang dipakai adalah Asia/Makassar, sesuai lokasi operasional sekolah.

## 2.3 Biometrik Wajah

Biometrik adalah pengenalan individu berdasarkan karakteristik fisiologis atau perilaku (Jain, Ross, & Prabhakar, 2004). Wajah merupakan salah satu modalitas biometrik yang menarik karena pengambilannya dapat dilakukan tanpa kontak fisik dan relatif alami bagi pengguna. Namun, wajah juga memiliki keterbatasan: dapat berubah karena pencahayaan, ekspresi, usia, aksesori, dan pose. Berbeda dengan sidik jari yang relatif stabil, wajah adalah objek tiga dimensi yang diproyeksikan ke citra dua dimensi, sehingga variasi pengambilan sangat memengaruhi hasil.

Sistem pengenalan wajah umumnya dibagi menjadi dua tugas: verifikasi (1:1) dan identifikasi (1:N). Verifikasi menjawab pertanyaan “apakah wajah ini benar milik orang yang diklaim?”, sedangkan identifikasi menjawab “siapa orang ini di antara sekumpulan kandidat?”. Pada absensi kelas, tugas yang dihadapi lebih dekat ke identifikasi terbatas, karena sistem harus mencocokkan wajah yang dipindai dengan daftar siswa pada rombel tertentu. Pembatasan kandidat pada rombel adalah keputusan desain yang penting: semakin kecil himpunan kandidat, semakin kecil peluang salah cocok, tetapi semakin besar risiko siswa di luar rombel tidak dikenali.

Evaluasi biometrik tidak cukup dengan akurasi. Dalam literatur biometrik dikenal False Acceptance Rate (FAR), yaitu proporsi percobaan impostor yang salah diterima, dan False Rejection Rate (FRR), yaitu proporsi percobaan genuine yang salah ditolak (Bolle et al., 2004). Kedua metrik saling bertukar: menurunkan FAR biasanya menaikkan FRR, dan sebaliknya. Titik di mana FAR sama dengan FRR disebut Equal Error Rate (EER). Pada konteks absensi, false acceptance lebih berbahaya karena dapat mencatat siswa lain sebagai hadir, sedangkan false rejection masih dapat dikoreksi secara manual. Karena itu, threshold perlu dipilih dengan mempertimbangkan risiko tersebut, bukan hanya memaksimalkan akurasi.

Isu lain yang tidak dapat diabaikan adalah bias demografis. Grother, Ngan, dan Hanaoka (2019) menunjukkan bahwa kinerja pengenalan wajah dapat berbeda antarkelompok demografis. Pada konteks sekolah, perbedaan ini dapat dipengaruhi oleh usia, jenis kelamin, warna kulit, pemakaian hijab, kacamata, atau kondisi pencahayaan. Penelitian ini tidak melakukan audit bias secara mendalam, tetapi mencatatnya sebagai keterbatasan dan merekomendasikan evaluasi lanjutan.

## 2.4 Pipeline Pengenalan Wajah

Pipeline pengenalan wajah pada sistem ini terdiri atas tujuh tahap: akuisisi citra, decode dan orientasi, deteksi wajah, quality gate, penyelarasan dan ekstraksi embedding, pencocokan, dan keputusan. Gambar 2.2 menyajikan alur tersebut.

![Gambar 2.2 Pipeline verifikasi wajah pada sistem](assets/fig_pipeline_wajah.png)

Tahap akuisisi menerima citra dari kamera atau berkas. Citra kemudian didekode, diorientasikan berdasarkan EXIF, dan dikonversi ke RGB. Format yang diterima adalah JPEG, PNG, dan WebP, dengan batas ukuran berkas dan resolusi untuk mengurangi risiko decompression bomb. Tahap deteksi mencari wajah dan lima titik landmark. Tahap quality gate menolak wajah yang terlalu kecil, terlalu blur, terlalu gelap, atau memiliki pose ekstrem. Tahap penyelarasan memotong wajah menjadi citra yang sejajar, lalu model pengenal mengekstrak embedding. Tahap pencocokan membandingkan embedding dengan template yang tersimpan. Tahap keputusan menentukan apakah hasilnya cocok, ambigu, atau tidak cocok.

Setiap tahap dapat menjadi sumber kegagalan. Deteksi dapat gagal pada wajah yang sangat kecil atau tertutup. Quality gate dapat menolak wajah yang sebenarnya valid bila ambang terlalu ketat. Penyelarasan dapat menghasilkan crop yang buruk bila landmark tidak akurat. Pencocokan dapat menghasilkan false match bila threshold terlalu rendah. Oleh karena itu, evaluasi harus melihat distribusi skor dan jenis kegagalan, bukan hanya persentase keberhasilan.

## 2.5 Detektor Wajah YuNet

YuNet adalah detektor wajah ringan yang dirancang untuk aplikasi waktu nyata pada CPU. Wu, Peng, dan Yu (2023) melaporkan bahwa YuNet mampu berjalan pada kecepatan milidetik untuk berbagai resolusi, sehingga cocok untuk perangkat tanpa GPU. Model ini tersedia dalam format ONNX dan dapat digunakan melalui OpenCV. Pada sistem ini, YuNet dipanggil melalui `cv2.FaceDetectorYN` dengan parameter confidence threshold, NMS threshold, dan top-k.

Secara operasional, detektor menerima citra BGR dan mengembalikan sejumlah baris. Setiap baris berisi koordinat kotak pembatas, lima titik landmark (mata kiri, mata kanan, hidung, sudut mulut kiri, sudut mulut kanan), dan skor deteksi. Sistem membatasi ukuran input agar biaya komputasi terkendali. Bila ukuran citra melebihi batas, citra diperkecil, dideteksi, lalu koordinat hasil dipetakan kembali ke ukuran asli. Pendekatan ini menjaga akurasi deteksi pada wajah yang cukup besar sekaligus mengurangi waktu inferensi.

Salah satu masalah praktis pada aplikasi web adalah orientasi citra. Kamera ponsel dapat menghasilkan citra yang diputar, terutama pada perangkat Android tertentu. Untuk mengatasinya, sistem mencoba deteksi pada citra asli, lalu mencoba rotasi 90, 180, dan 270 derajat bila tidak ada wajah yang terdeteksi. Hasil deteksi pada citra yang diputar dipetakan kembali ke koordinat asli. Mekanisme ini meningkatkan robustness, tetapi menambah latensi ketika deteksi awal gagal.

## 2.6 Pengenal Wajah SFace

SFace adalah model pengenalan wajah yang diperkenalkan oleh Zhong et al. (2021). Model ini menggunakan loss yang menggabungkan batasan sudut dan sigmoid, serta menghasilkan embedding 128 dimensi. Ukuran embedding yang relatif kecil membuat SFace menarik untuk sistem dengan sumber daya terbatas. Pada sistem ini, SFace digunakan melalui `cv2.FaceRecognizerSF`. Wajah yang telah dideteksi diselaraskan dengan `alignCrop` menggunakan lima landmark, lalu `feature` mengekstrak vektor 128 dimensi.

Embedding kemudian dinormalisasi dengan norma L2. Normalisasi penting karena cosine similarity mengukur sudut antara dua vektor, bukan panjangnya. Tanpa normalisasi, vektor dengan norma besar dapat mendominasi perhitungan. Setelah normalisasi, setiap vektor berada pada permukaan bola satuan, sehingga cosine similarity berada pada rentang -1 sampai 1.

Sistem menyimpan hanya embedding, bukan foto wajah mentah. Keputusan ini diambil untuk mengurangi risiko privasi: bila basis data bocor, penyerang tidak langsung mendapatkan citra wajah, meskipun embedding tetap merupakan data biometrik yang harus dilindungi. Setiap template memiliki hash SHA-256 dari embedding float32 yang dinormalisasi. Hash digunakan untuk deduplikasi eksak, sedangkan cosine similarity digunakan untuk deduplikasi mendekati.

## 2.7 Cosine Similarity, Threshold, dan Margin

Pencocokan wajah pada sistem ini menggunakan cosine distance, yaitu satu dikurangi cosine similarity. Untuk dua vektor A dan B, cosine similarity didefinisikan sebagai berikut.

```text
cos(A, B) = (A · B) / (||A|| ||B||)
distance  = 1 - cos(A, B)
```

Karena embedding telah dinormalisasi, cosine similarity sama dengan dot product. Nilai yang mendekati 1 menunjukkan kemiripan tinggi. Sistem menggunakan threshold awal 0,4 dan margin 0,05. Threshold menentukan batas minimum similarity agar sebuah wajah dianggap cocok. Margin menentukan selisih minimum antara kandidat terbaik dan kandidat kedua agar keputusan tidak dianggap ambigu.

Margin dihitung antar-siswa, bukan antar-template. Ini penting karena seorang siswa dapat memiliki beberapa template. Bila margin dihitung antar-baris template, dua template milik siswa yang sama dapat dianggap sebagai dua kandidat berbeda, sehingga wajah siswa tersebut justru ditolak sebagai ambigu. Sistem mengatasi masalah ini dengan mengagregasi jarak per siswa menggunakan nilai minimum, lalu memeringkat siswa berdasarkan jarak terkecil. Dengan demikian, satu siswa hanya muncul satu kali dalam daftar kandidat.

Keputusan verifikasi memiliki empat kemungkinan. `MATCHED` berarti kandidat terbaik melewati threshold dan selisihnya dengan kandidat kedua melewati margin. `NO_MATCH` berarti kandidat terbaik berada di bawah threshold. `AMBIGUOUS` berarti selisih dua kandidat terbaik terlalu kecil. `NO_ENROLLED_FACES` berarti tidak ada siswa pada rombel tersebut yang memiliki template. Hasil ini dikembalikan dengan status HTTP 200 agar antarmuka dapat memberi panduan, sedangkan kesalahan input atau engine tetap dikembalikan sebagai 422 atau 503.

## 2.8 PostgreSQL, pgvector, dan HNSW

Penyimpanan embedding memerlukan tipe data khusus. PostgreSQL menyediakan ekstensi pgvector yang menambahkan tipe `vector`, operator jarak, dan indeks aproksimatif. Pada sistem ini, kolom embedding bertipe `vector(128)`. Pencarian kemiripan menggunakan operator cosine distance dan diurutkan secara menaik.

Untuk mempercepat pencarian, sistem membuat indeks HNSW (Hierarchical Navigable Small World) dengan parameter `m = 16` dan `ef_construction = 64`. HNSW adalah struktur graf yang memungkinkan pencarian tetangga terdekat secara aproksimatif dengan kompleksitas sublinear (Malkov & Yashunin, 2020). Namun, HNSW tidak secara langsung mendukung agregasi `MIN` per siswa. Karena itu, sistem mengambil top-k baris terlebih dahulu, lalu mengagregasi per siswa. Nilai k dihitung sebagai `limit × maksimum template per siswa` agar template terbaik dari kandidat teratas tetap masuk ke himpunan kandidat.

Pendekatan ini memiliki trade-off. HNSW mempercepat pencarian pada basis data besar, tetapi hasilnya aproksimatif. Pada skala satu sekolah, jumlah template relatif kecil, sehingga pemindaian exact masih memungkinkan. Sistem menyediakan konfigurasi `FACE_USE_VECTOR_INDEX` untuk mematikan top-k HNSW dan memakai pemindaian exact saat kalibrasi. Perbandingan kedua mode ini penting untuk memastikan bahwa indeks tidak menurunkan kualitas keputusan.

## 2.9 Quality Gate Citra Wajah

Quality gate bertujuan menolak citra yang tidak layak sebelum embedding diekstrak. Pada sistem ini, quality gate mencakup lima pemeriksaan. Pertama, ukuran kotak wajah minimum. Kedua, skor deteksi minimum. Ketiga, pose wajah, yang dihitung dari landmark mata dan hidung. Keempat, apakah wajah terpotong di tepi citra. Kelima, ketajaman dan kecerahan.

Ketajaman diukur dengan variansi Laplacian pada area wajah yang dikonversi ke grayscale. Laplacian adalah operator turunan kedua yang merespons perubahan intensitas. Variansi nilai Laplacian tinggi menunjukkan banyak tepi tajam, sedangkan variansi rendah menunjukkan citra blur. Metode ini lazim digunakan sebagai fokus measure dan telah dibandingkan dengan metode Tenengrad dalam Pech-Pacheco et al. (2000). Kecerahan diukur sebagai rata-rata intensitas grayscale. Ambang kecerahan minimum mencegah wajah yang terlalu gelap, sedangkan ambang maksimum mencegah overexposure.

Pose dihitung secara aproksimatif. Roll dihitung dari sudut garis antara kedua mata. Yaw diproksikan dari posisi hidung relatif terhadap titik tengah mata, dinormalisasi terhadap lebar wajah. Pitch tidak tersedia secara langsung dari landmark YuNet, sehingga tidak digunakan sebagai gate. Pendekatan ini tidak menggantikan estimasi pose tiga dimensi, tetapi cukup untuk menolak wajah yang terlalu miring pada penggunaan kelas.

Ambang quality gate berbeda untuk enrollment, verifikasi, dan bulk. Enrollment memakai ambang ketajaman yang lebih longgar karena foto profil siswa sering berasal dari sumber kecil atau terkompresi. Verifikasi memakai ambang yang lebih ketat karena keputusan langsung memengaruhi absensi. Bulk memakai ambang menengah karena foto grup sering memiliki wajah yang lebih kecil. Perbedaan ini menunjukkan bahwa quality gate bukan satu angka universal, melainkan kebijakan yang bergantung pada konteks.

## 2.10 Arsitektur Web Mobile

Sistem ini menggunakan arsitektur client-server dengan pemisahan frontend dan backend. Frontend dibangun dengan Next.js Pages Router dan React, sedangkan backend dibangun dengan FastAPI. Keduanya berkomunikasi melalui REST API pada prefix `/api/v1`. Pada lingkungan produksi, nginx bertindak sebagai reverse proxy yang menyatukan origin frontend dan backend. Gambar 2.3 menyajikan arsitektur sistem.

![Gambar 2.3 Arsitektur sistem absensi siswa](assets/fig_arsitektur.png)

Pemisahan frontend dan backend memberikan beberapa keuntungan. Frontend dapat diuji secara terpisah dengan Playwright, backend dapat diuji dengan pytest, dan kontrak API dapat didokumentasikan melalui OpenAPI. Namun, pemisahan ini juga menambah kompleksitas: autentikasi harus lintas origin, CORS perlu dikonfigurasi, dan kesalahan jaringan harus ditangani di antarmuka. Pada sistem ini, access token disimpan di penyimpanan lokal peramban dan refresh token disimpan dalam cookie HttpOnly. Pola ini memudahkan permintaan API, tetapi memiliki risiko XSS bila access token dapat dicuri. Risiko tersebut dicatat sebagai keterbatasan dan bahan perbaikan.

Frontend menggunakan Pendekatan client-side rendering dengan TanStack Query untuk mengambil dan menyimpan data server. Halaman-halaman utama mencakup dashboard, master data, absensi harian, absensi wajah, absensi ujian, absensi guru, kartu pelajar, kartu ujian, jadwal, dan laporan. Antarmuka dirancang mobile-first karena guru menggunakan ponsel saat berada di kelas. Target sentuh minimal 44 × 44 px, filter ditempatkan dalam modal, dan pesan status ditampilkan sebagai teks, bukan hanya warna.

## 2.11 Autentikasi, Otorisasi, dan Audit

Autentikasi pada sistem ini menggunakan username dan password. Password di-hash dengan bcrypt. Setelah login berhasil, server menerbitkan access token JWT berumur 30 menit dan refresh token berumur 7 hari. Access token dikirim melalui header `Authorization: Bearer`, sedangkan refresh token disimpan sebagai cookie HttpOnly, Secure, dan SameSite Lax. Refresh token dapat diperbarui melalui endpoint khusus, dan logout menghapus cookie tersebut.

Otorisasi menggunakan Role-Based Access Control (RBAC) dengan dua peran utama: Admin dan Guru. Admin dapat mengelola master data, jadwal, kartu, laporan, dan seluruh sesi absensi. Guru hanya dapat membuka sesi untuk jadwal yang diampu, mencatat kehadiran pada sesi tersebut, dan melihat data yang relevan. Pada absensi guru, terdapat pemeriksaan tambahan berupa jaringan sekolah. Server hanya menerima check-in/check-out dari alamat IP yang berada dalam CIDR sekolah, dengan aturan trust proxy untuk membaca IP asli di belakang nginx.

Audit dilakukan pada beberapa tingkat. Setiap record absensi menyimpan waktu dan sumber pencatatan. Setiap sesi menyimpan pembuka dan penutup. Setiap pendaftaran atau penghapusan template wajah dicatat di `face_audit_logs` beserta aktor, aksi, dan waktu. Namun, sistem belum memiliki audit log umum untuk semua perubahan master data. Keterbatasan ini relevan untuk penelitian lanjutan, terutama bila sistem digunakan dalam skala sekolah penuh.

## 2.12 QR Code, PDF, dan Kartu

Kartu pelajar dan kartu ujian menggunakan ukuran CR80, yaitu 85,6 × 53,98 mm. Setiap kartu memiliki dua sisi. Sisi depan memuat identitas siswa, foto, NISN, kelas, dan QR code. Sisi belakang memuat informasi sekolah dan catatan penggunaan. QR code dibuat dari UUID siswa, bukan NISN, karena UUID bersifat stabil dan tidak mudah ditebak. QR code menggunakan error correction level H dan menambahkan logo di tengah, dengan tetap menyisakan area data yang cukup.

PDF dibuat di backend menggunakan ReportLab. Pendekatan ini memastikan ukuran kartu konsisten dan tidak bergantung pada pengaturan printer peramban. Ekspor batch dibatasi 500 kartu per berkas untuk menjaga waktu respons dan ukuran berkas. Foto siswa diambil dari penyimpanan terlindungi; bila foto tidak tersedia atau tidak dapat dibaca, kartu menampilkan inisial nama. Laporan absensi juga diekspor dalam PDF atau XLSX, dengan kolom tanggal, nama siswa, NISN, rombel, mata pelajaran, sesi, status, waktu masuk, waktu pulang, dan catatan.

## 2.13 Privasi dan Pelindungan Data Pribadi

Data wajah termasuk data biometrik yang bersifat spesifik menurut Undang-Undang Nomor 27 Tahun 2022 tentang Pelindungan Data Pribadi. Data anak juga termasuk kategori khusus. Oleh karena itu, pengelolaan template wajah harus memenuhi prinsip pengumpulan yang terbatas, tujuan yang jelas, persetujuan, keamanan, dan penghapusan. Sistem ini mengambil beberapa langkah: hanya menyimpan embedding, tidak menyimpan foto wajah mentah, membatasi kandidat pada rombel sesi, mencatat audit enrollment, dan menyediakan endpoint purge template.

Meskipun demikian, kepatuhan privasi tidak selesai dengan fitur teknis. Sekolah perlu memiliki kebijakan retensi, prosedur persetujuan orang tua/wali, mekanisme penarikan persetujuan, dan prosedur penanganan insiden. Embedding juga tetap merupakan data biometrik; bila bocor, informasi tersebut dapat disalahgunakan untuk pencocokan. Penyimpanan pada disk terenkripsi, pembatasan akses basis data, dan audit akses merupakan kontrol yang perlu ditambahkan pada tahap produksi. Penelitian ini membahas kontrol tersebut secara konseptual dan menilai implementasi yang ada, bukan memberikan jaminan kepatuhan hukum penuh.

## 2.14 Metode Pengembangan Perangkat Lunak

Penelitian ini menggunakan pendekatan Research and Development (R&D) dengan model prototype. Sugiyono (2019) menjelaskan R&D sebagai metode yang digunakan untuk menghasilkan produk tertentu dan menguji keefektifan produk tersebut. Model prototype dipilih karena kebutuhan sekolah tidak sepenuhnya dapat ditetapkan di awal. Guru dan admin perlu melihat prototipe untuk memberikan umpan balik, terutama pada alur absensi dan tampilan kamera.

Tahapan prototype meliputi komunikasi, perencanaan cepat, pemodelan, konstruksi, dan penyerahan. Pada praktiknya, tahapan ini bersifat iteratif. Hasil pengujian dapat memicu revisi desain, lalu konstruksi ulang. Dokumen ini mencatat iterasi yang terlihat pada repositori, misalnya perubahan dari InsightFace ke SFace, penambahan sesi absensi, dan perbaikan margin antar-siswa.

Model prototype memiliki keterbatasan. Karena fokus pada iterasi cepat, dokumentasi dan pengujian menyeluruh kadang tertinggal. Penelitian ini mencoba menutup celah tersebut dengan menyusun inventaris fitur, algoritma, dan skenario uji yang dapat ditelusuri. Dengan demikian, artefak yang dihasilkan tidak hanya berfungsi, tetapi juga dapat dipelihara dan dievaluasi.

## 2.15 Pengujian Perangkat Lunak dan Evaluasi

Pengujian perangkat lunak pada penelitian ini dibagi menjadi empat lapis. Pertama, pengujian unit dan integrasi backend menggunakan pytest. Kedua, pengujian unit frontend menggunakan Vitest. Ketiga, pengujian end-to-end menggunakan Playwright pada Chromium. Keempat, pengujian akurasi wajah dan usability yang melibatkan data dan responden.

Pengujian black-box digunakan untuk memeriksa perilaku sistem dari sudut pandang pengguna tanpa melihat implementasi internal. Setiap skenario memiliki masukan, hasil yang diharapkan, dan bukti. Pengujian ini cocok untuk memverifikasi aturan bisnis seperti penolakan sesi tertutup, pembatasan siswa di luar rombel, dan idempotensi scan ganda.

Pengujian akurasi wajah menggunakan confusion matrix. Empat kategori yang dihitung adalah True Positive (TP), True Negative (TN), False Positive (FP), dan False Negative (FN). Dari kategori tersebut dapat dihitung accuracy, precision, recall, F1, FAR, dan FRR. Pengujian usability menggunakan System Usability Scale (SUS) yang dikembangkan oleh Brooke (1996). SUS terdiri atas sepuluh pernyataan dengan skala Likert lima titik. Skor akhir dihitung dengan rumus 2,5 × [Σ(pernyataan ganjil: skor − 1) + Σ(pernyataan genap: 5 − skor)]. Bangor, Kortum, dan Miller (2008) serta Lewis (2018) membahas interpretasi skor SUS dan reliabilitasnya.

Pengujian keamanan mengacu pada OWASP Application Security Verification Standard 5.0.0 dan OWASP Top 10:2021. Pengujian privasi mengacu pada prinsip UU PDP dan ISO/IEC 30107-3:2023 untuk kesadaran akan serangan presentasi. ISO/IEC 30107-3 tidak diimplementasikan secara penuh, tetapi dipakai untuk menjelaskan keterbatasan sistem karena belum memiliki liveness detection.

## 2.16 Penelitian Terdahulu

Penelitian terdahulu yang relevan dapat dikelompokkan menjadi tiga: metode pengenalan wajah, detektor wajah ringan, dan evaluasi biometrik. Tabel 2.1 merangkum penelitian yang menjadi rujukan utama.

Tabel 2.1 Matriks penelitian terdahulu

| Peneliti (tahun) | Fokus | Metode/temuan | Relevansi | Keterbatasan untuk penelitian ini |
|---|---|---|---|---|
| Schroff et al. (2015) | Face recognition | FaceNet, triplet loss, embedding Euclidean | Dasar embedding wajah | Bukan model yang dipakai sistem |
| Deng et al. (2019) | Face recognition | ArcFace, additive angular margin | Pembanding konsep margin | Komputasi lebih berat |
| Zhong et al. (2021) | Face recognition | SFace, sigmoid-constrained hypersphere loss, 128-d | Model yang dipakai | Perlu kalibrasi threshold lokal |
| Wu et al. (2023) | Deteksi wajah | YuNet, detektor ringan CPU | Detektor yang dipakai | Bergantung kualitas citra |
| Kortli et al. (2020) | Survei | Taksonomi sistem pengenalan wajah | Kerangka literatur | Tidak spesifik sekolah |
| Adjabi et al. (2020) | Survei | Perkembangan metode dan tantangan | Konteks penelitian | Tidak membahas absensi |
| Wang & Deng (2021) | Survei | Deep face recognition | Dasar deep learning | Fokus pada model, bukan sistem |
| Grother et al. (2019) | Evaluasi | FRVT, efek demografis | Peringatan bias | Bukan data Indonesia |

Sumber: diolah dari referensi terkait, 2026.

Dari tabel tersebut terlihat bahwa penelitian tentang model pengenalan wajah sudah banyak, tetapi penelitian yang menghubungkan model dengan aturan bisnis absensi sekolah, evaluasi usability, dan kepatuhan privasi masih terbatas. Celah inilah yang ingin diisi penelitian ini: bukan menciptakan model baru, tetapi mengintegrasikan model yang tersedia ke dalam sistem absensi yang dapat digunakan dan dievaluasi secara holistik.

## 2.17 Kerangka Pemikiran

Kerangka pemikiran penelitian ini menghubungkan kebutuhan sekolah, teknologi yang dipilih, artefak yang dibangun, dan evaluasi yang dilakukan. Kebutuhan sekolah menjadi masukan bagi analisis kebutuhan. Analisis kebutuhan menghasilkan rancangan sistem yang mencakup model data, API, dan antarmuka. Rancangan diimplementasikan menjadi prototipe. Prototipe diuji melalui pengujian fungsional, akurasi wajah, usability, dan keamanan. Hasil pengujian menjadi umpan balik bagi perbaikan sistem dan dasar kesimpulan. Gambar 2.4 menyajikan alur tersebut.

![Gambar 2.4 Alur penelitian pengembangan dan evaluasi](assets/fig_alur_penelitian.png)

Dengan kerangka ini, penelitian tidak berhenti pada “sistem berhasil dibangun”, tetapi sampai pada pertanyaan “seberapa baik sistem bekerja, untuk siapa, dalam kondisi apa, dan dengan risiko apa”. Pendekatan ini penting karena sistem absensi wajah menyentuh data pribadi siswa dan keputusan administratif yang berdampak.

# BAB III METODOLOGI PENELITIAN

## 3.1 Jenis Penelitian

Penelitian ini menggunakan pendekatan Research and Development (R&D) dengan model pengembangan prototype. R&D dipilih karena tujuan penelitian adalah menghasilkan produk perangkat lunak sekaligus menguji kelayakannya. Model prototype dipilih karena kebutuhan pengguna di sekolah belum sepenuhnya stabil pada tahap awal. Guru dan admin perlu melihat purwarupa untuk memberikan umpan balik, terutama pada alur absensi, tampilan kamera, dan proses koreksi data.

Model prototype memiliki lima tahap: komunikasi, perencanaan cepat, pemodelan, konstruksi, dan penyerahan. Pada penelitian ini, tahap komunikasi dilakukan melalui observasi dan wawancara dengan pihak sekolah. Tahap perencanaan cepat menghasilkan daftar kebutuhan dan prioritas. Tahap pemodelan menghasilkan use case, model data, rancangan API, dan rancangan antarmuka. Tahap konstruksi menghasilkan prototipe perangkat lunak. Tahap penyerahan dilakukan melalui pengujian dan dokumentasi. Siklus dapat berulang bila pengujian menemukan masalah.

Selain R&D, penelitian ini mengandung komponen evaluasi kuantitatif. Evaluasi kuantitatif digunakan untuk mengukur akurasi verifikasi wajah dan usability. Kombinasi R&D dan evaluasi dipilih agar penelitian tidak hanya menghasilkan artefak, tetapi juga bukti tentang kualitas artefak tersebut. Dengan demikian, pertanyaan penelitian dapat dijawab secara lebih utuh: sistem apa yang dibangun, bagaimana kinerjanya, dan sejauh mana sistem dapat diterima pengguna.

## 3.2 Lokasi dan Waktu Penelitian

Lokasi penelitian adalah SMPI Bina Cendekia Aqwam. Pengambilan data dilakukan di lingkungan sekolah, dengan perangkat yang digunakan guru dan admin. Waktu penelitian direncanakan selama enam bulan, mencakup studi pendahuluan, pengembangan, pengujian, dan penyusunan laporan. Jadwal rinci disajikan pada Tabel 3.4.

Karena sistem dijalankan pada jaringan intranet sekolah, pengujian performa dilakukan pada jaringan yang sama atau yang setara. Pengujian di luar jaringan sekolah dapat menghasilkan latensi yang berbeda dan tidak boleh dicampur dengan data utama. Bila pengujian dilakukan pada jaringan lain, kondisi tersebut harus dicatat sebagai variabel pengganggu.

## 3.3 Subjek dan Sampel Penelitian

Subjek penelitian terdiri atas tiga kelompok. Kelompok pertama adalah admin sekolah yang mengelola master data, jadwal, kartu, dan laporan. Kelompok kedua adalah guru yang menggunakan absensi harian, absensi wajah, dan absensi guru. Kelompok ketiga adalah siswa yang datanya digunakan untuk evaluasi akurasi wajah.

Untuk evaluasi usability, sampel yang disarankan adalah 15–25 guru/admin. Jumlah ini cukup untuk memperoleh gambaran awal SUS, meskipun bukan sampel representatif seluruh guru Indonesia. Untuk evaluasi akurasi wajah, sampel minimal 30 siswa dengan 5 foto enrollment dan 10 foto uji per siswa. Jumlah ini menghasilkan 300 citra uji dan sekitar 870 pasangan impostor bila seluruh pasangan siswa berbeda dihitung. Bila sumber daya memungkinkan, jumlah siswa dapat ditingkatkan menjadi 50–60.

Teknik pengambilan sampel menggunakan purposive sampling. Siswa dipilih berdasarkan ketersediaan persetujuan orang tua/wali dan variasi kondisi yang dibutuhkan, seperti pemakaian kacamata, hijab, dan jenis kelamin. Guru dipilih berdasarkan keterlibatan dalam proses absensi. Pemilihan purposif tidak menghasilkan generalisasi statistik, tetapi memadai untuk studi kasus pengembangan sistem.

## 3.4 Teknik Pengumpulan Data

Data dikumpulkan melalui lima teknik. Pertama, observasi proses absensi di sekolah untuk memahami alur kerja, kendala, dan waktu yang dibutuhkan. Kedua, wawancara semi-terstruktur dengan admin dan guru untuk menggali kebutuhan fungsional dan non-fungsional. Ketiga, studi dokumentasi terhadap dokumen sekolah, jadwal, kartu, dan laporan yang ada. Keempat, pengujian perangkat lunak untuk memperoleh data fungsional, akurasi, latensi, dan usability. Kelima, studi literatur untuk membangun landasan teori dan memilih metode evaluasi.

Observasi dan wawancara dicatat dalam bentuk catatan lapangan dan transkrip ringkas. Data tersebut dianalisis secara tematik untuk menghasilkan kebutuhan. Pengujian perangkat lunak menghasilkan log, tangkapan layar, berkas PDF/XLSX, dan tabel hasil. Data wajah disimpan dalam bentuk embedding dan metadata, bukan foto mentah, sesuai prinsip privasi.

Data sekunder berasal dari repositori proyek, meliputi kode sumber, migrasi basis data, konfigurasi, dokumentasi, dan hasil pengujian yang sudah ada. Data sekunder ini digunakan untuk menyusun inventaris fitur, algoritma, dan tech stack. Setiap klaim dari data sekunder diverifikasi silang dengan kode. Bila dokumentasi berbeda dengan kode, kode dianggap sebagai sumber kebenaran dan perbedaan dicatat.

## 3.5 Instrumen Penelitian

Instrumen penelitian terdiri atas pedoman wawancara, checklist observasi, lembar skenario uji black-box, protokol pengambilan data wajah, kuesioner SUS, dan checklist keamanan/privasi. Tabel 3.1 merangkum instrumen dan penggunaannya.

Tabel 3.1 Instrumen penelitian

| Instrumen | Sasaran | Data yang diambil | Cara analisis |
|---|---|---|---|
| Pedoman wawancara | Admin, guru | Kebutuhan, kendala, ekspektasi | Analisis tematik |
| Checklist observasi | Proses absensi | Langkah, waktu, dokumen | Deskriptif |
| Skenario black-box | Sistem | Expected vs actual | Persentase lulus |
| Protokol data wajah | Siswa | Citra, kondisi, split | Confusion matrix |
| Kuesioner SUS | Guru/admin | 10 item Likert | Skor SUS |
| Checklist keamanan | Sistem | Kontrol akses, data, audit | Kesesuaian |
| Log performa | Sistem | Latensi, FPS, error | Deskriptif |

Sumber: disusun penulis, 2026.

Kuesioner SUS menggunakan sepuluh pernyataan standar dalam bahasa Indonesia. Responden memberi nilai 1 (sangat tidak setuju) sampai 5 (sangat setuju). Pernyataan ganjil bersifat positif, pernyataan genap bersifat negatif. Skor dihitung dengan rumus yang dijelaskan pada Subbab 3.10. Instrumen lengkap ada pada Lampiran F.

## 3.6 Prosedur Pengembangan Prototype

Prosedur pengembangan mengikuti lima tahap prototype yang diadaptasi dari Pressman dan Maxim (2020). Tabel 3.2 memetakan tahap, aktivitas, dan keluaran.

Tabel 3.2 Tahapan pengembangan prototype

| Tahap | Aktivitas | Keluaran |
|---|---|---|
| Komunikasi | Observasi, wawancara, studi dokumen | Daftar kebutuhan |
| Perencanaan cepat | Prioritas fitur, ruang lingkup MVP | Backlog dan batasan |
| Pemodelan | Use case, ERD, API, UI | Dokumen rancangan |
| Konstruksi | Implementasi backend/frontend, migrasi | Prototipe berjalan |
| Penyerahan | Pengujian, dokumentasi, umpan balik | Laporan dan revisi |

Sumber: diadaptasi dari Pressman dan Maxim (2020), 2026.

Pada tahap komunikasi, peneliti mengidentifikasi aktor, proses bisnis, dan aturan yang harus dipenuhi. Contoh aturan yang ditemukan adalah perlunya memisahkan sesi per jadwal dan tanggal, pembatasan absensi guru pada jaringan sekolah, serta kebutuhan konfirmasi sebelum pencatatan hasil wajah grup. Aturan-aturan ini kemudian diterjemahkan menjadi kebutuhan fungsional.

Pada tahap perencanaan cepat, fitur diprioritaskan berdasarkan nilai dan risiko. Fitur inti yang harus ada adalah autentikasi, master data, jadwal, sesi absensi, pencatatan kehadiran, dan laporan. Fitur pendukung adalah kartu, absensi guru, absensi ujian, dan verifikasi wajah. Fitur eksperimental seperti face testing dan bulk face attendance dikembangkan setelah fitur inti stabil.

Pada tahap pemodelan, use case disusun untuk setiap aktor. ERD disusun untuk memastikan relasi antar-entitas, terutama relasi antara siswa, jadwal, sesi, dan record kehadiran. Rancangan API disusun berdasarkan resource dan operasi. Rancangan antarmuka mengikuti prinsip mobile-first, dengan target sentuh 44 px dan penempatan filter dalam modal.

Pada tahap konstruksi, backend dan frontend dikembangkan secara paralel. Backend menggunakan FastAPI, SQLAlchemy, Pydantic, dan Alembic. Frontend menggunakan Next.js Pages Router, React, TypeScript, TanStack Query, dan Tailwind CSS. Model wajah diintegrasikan melalui OpenCV. Pengujian unit dan integrasi dijalankan selama konstruksi, sedangkan pengujian end-to-end dijalankan setelah alur utama tersedia.

Pada tahap penyerahan, prototipe diuji dengan skenario black-box, data wajah, dan responden guru. Hasil pengujian dianalisis dan digunakan untuk merevisi sistem. Dokumentasi teknis diperbarui, termasuk catatan perbedaan antara dokumentasi lama dan implementasi aktual.

## 3.7 Perancangan Sistem

Perancangan sistem mencakup perancangan proses, data, API, dan antarmuka. Perancangan proses menggunakan use case untuk memetakan interaksi aktor dengan sistem. Aktor utama adalah Admin dan Guru. Use case utama meliputi login, kelola master data, kelola jadwal, buka/tutup sesi, catat kehadiran, enrollment wajah, verifikasi wajah, cetak kartu, dan ekspor laporan.

Perancangan data menggunakan entity relationship diagram (ERD). Entitas inti adalah `users`, `teachers`, `students`, `rombels`, `subjects`, `schedule_events`, `attendance_sessions`, `daily_attendances`, `student_faces`, dan `face_audit_logs`. Relasi antara siswa dan template wajah bersifat one-to-many, dengan batas maksimum lima template per siswa. Relasi antara jadwal dan sesi bersifat one-to-many, dengan kendala unik pada pasangan jadwal dan tanggal. Gambar 3.1 menyajikan ERD ringkas.

![Gambar 3.1 ERD ringkas entitas inti](assets/fig_erd.png)

Perancangan API mengikuti gaya REST dengan prefix `/api/v1`. Setiap resource memiliki endpoint untuk membaca, membuat, mengubah, dan menghapus, dengan pengecualian pada resource yang bersifat append-only seperti audit log. Autentikasi menggunakan bearer token. Otorisasi diperiksa pada level dependency dan pada level query, misalnya guru hanya dapat mengakses sesi milik jadwalnya.

Perancangan antarmuka mengikuti prinsip mobile-first. Halaman absensi menampilkan pilihan jadwal hari ini, status sesi, input QR/NISN, tombol absensi wajah, daftar siswa, dan log sesi. Halaman absensi wajah menampilkan kamera besar, overlay kotak wajah, daftar siswa yang terdeteksi, dan tombol submit. Halaman laporan menampilkan filter dalam modal dan hasil dalam tabel yang dapat diekspor.

## 3.8 Implementasi

Implementasi dilakukan pada repositori monorepo dengan dua aplikasi: `apps/backend` dan `apps/frontend`. Backend menggunakan Python 3.12, FastAPI, SQLAlchemy 2.0, psycopg 3, Alembic, Pydantic v2, dan OpenCV. Frontend menggunakan Next.js 16.4.5 dengan Pages Router, React 18.3.1, TypeScript, TanStack Query, Axios, Tailwind CSS, MediaPipe Tasks Vision, dan ZXing. Basis data menggunakan PostgreSQL 16 dengan ekstensi pgvector.

Lingkungan pengembangan menggunakan Docker Compose dengan layanan `db`, `backend`, `frontend`, `nginx`, dan `jupyter` (profil opsional). Basis data tidak mempublikasikan port ke host, dan hanya backend yang terhubung ke jaringan database internal. Foto siswa disimpan pada volume `student_photos`, sedangkan data PostgreSQL disimpan pada volume `postgres_data`.

Implementasi verifikasi wajah menggunakan model ONNX yang diunduh saat build image. Model YuNet berukuran sekitar 228 KB, sedangkan SFace sekitar 37 MB. Model disimpan di `/models/sface` agar container tidak membutuhkan internet saat runtime. Engine dimuat secara lazy dan dihangatkan saat startup. Bila model tidak tersedia, endpoint wajah mengembalikan 503 dan health check melaporkan `unavailable`, sehingga kegagalan tidak membuat seluruh API mati.

## 3.9 Pengujian

Pengujian dibagi menjadi empat kelompok: fungsional, akurasi wajah, usability, dan keamanan/privasi. Pengujian fungsional menggunakan pendekatan black-box dan diperkuat dengan tes otomatis. Pengujian akurasi menggunakan data wajah yang dikumpulkan khusus. Pengujian usability menggunakan SUS. Pengujian keamanan menggunakan checklist yang diturunkan dari OWASP ASVS dan UU PDP.

### 3.9.1 Pengujian Fungsional

Pengujian fungsional mencakup 30 skenario yang tersebar pada modul autentikasi, otorisasi, master data, jadwal, sesi, absensi, wajah, guru, ujian, kartu, dan laporan. Setiap skenario memiliki ID, masukan, hasil yang diharapkan, dan bukti. Skenario lengkap ada pada Lampiran E. Ringkasan pengujian otomatis disajikan pada Tabel 3.3.

Tabel 3.3 Ringkasan data pengujian yang tersedia pada snapshot

{{TEST_COUNTS}}

Sumber: analisis statis repositori, 23 November 2026.

Angka pada Tabel 3.3 menunjukkan jumlah fungsi tes dan skenario, bukan tingkat kelulusan. Tingkat kelulusan harus diisi setelah tes dijalankan pada lingkungan yang bersih. Tes backend menggunakan SQLite untuk unit test dan pgvector untuk integrasi. Tes end-to-end menggunakan Playwright dengan engine wajah stub deterministik, sehingga tidak mengukur akurasi model asli. Oleh karena itu, hasil E2E tidak boleh dipakai sebagai bukti akurasi wajah.

### 3.9.2 Pengujian Akurasi Wajah

Pengujian akurasi wajah menggunakan protokol berikut. Setiap siswa menyumbangkan lima citra enrollment dan sepuluh citra uji. Citra uji diambil pada tiga kondisi pencahayaan (terang, sedang, redup), tiga jarak (dekat, sedang, jauh), dan dua kondisi aksesori (dengan/tanpa kacamata atau hijab). Setiap citra diberi label kondisi. Data dibagi menjadi set pengembangan untuk kalibrasi threshold dan set uji untuk pelaporan. Pembagian dilakukan pada level identitas, bukan pada level citra, agar tidak terjadi kebocoran identitas.

Pasangan genuine dibentuk dari citra uji siswa yang sama dengan template enrollment-nya. Pasangan impostor dibentuk dari citra uji siswa berbeda. Setiap pasangan menghasilkan skor cosine similarity. Skor kemudian dibandingkan dengan threshold untuk menghasilkan TP, TN, FP, dan FN. Dari sana dihitung FAR, FRR, accuracy, precision, recall, dan F1. Kurva ROC/DET dibuat dengan menyapu threshold dari 0,1 sampai 0,9. EER dihitung sebagai titik potong FAR dan FRR.

Latensi diukur pada endpoint scan, verify, dan record-bulk. Setiap permintaan dicatat waktunya di server dan di klien. Latensi dilaporkan sebagai mean, median, p95, dan p99. Pengukuran dilakukan pada kondisi jaringan sekolah dan pada kondisi tanpa beban lain. Pengukuran juga mencatat spesifikasi perangkat dan jumlah wajah per frame.

### 3.9.3 Pengujian Usability

Pengujian usability dilakukan dengan 15–25 guru/admin. Setiap responden mengerjakan empat tugas: membuka sesi absensi, mencatat kehadiran dengan QR/NISN, melakukan absensi wajah, dan mengekspor laporan. Setelah itu responden mengisi kuesioner SUS. Peneliti mencatat waktu penyelesaian tugas, tingkat keberhasilan, dan komentar. Data dianalisis secara deskriptif. Skor SUS rata-rata dibandingkan dengan interpretasi umum: di bawah 51 kurang, 51–67 cukup, 68–79 baik, dan 80 ke atas sangat baik. Interpretasi ini bersifat pragmatis dan tidak menggantikan norma lokal.

### 3.9.4 Pengujian Keamanan dan Privasi

Pengujian keamanan mencakup autentikasi, otorisasi, validasi input, penanganan unggahan, konfigurasi CORS, perlindungan terhadap injeksi, dan penanganan error. Checklist diturunkan dari OWASP ASVS 5.0.0. Pengujian privasi mencakup ada/tidaknya foto mentah, pembatasan akses template, audit enrollment, mekanisme purge, dan kejelasan persetujuan. Temuan dicatat sebagai “sesuai”, “sebagian”, atau “belum”. Temuan “belum” tidak otomatis berarti sistem gagal, tetapi menjadi dasar rekomendasi.

## 3.10 Analisis Data

Data fungsional dianalisis dengan menghitung persentase skenario yang lulus. Data akurasi dianalisis dengan confusion matrix dan metrik turunan. Data latensi dianalisis dengan statistik deskriptif dan boxplot. Data usability dianalisis dengan skor SUS dan analisis tematik komentar. Data kualitatif dari wawancara dianalisis dengan reduksi data, penyajian, dan penarikan kesimpulan.

Rumus metrik yang digunakan disajikan pada Tabel 3.4.

Tabel 3.4 Rumus metrik evaluasi

| Metrik | Rumus | Interpretasi |
|---|---|---|
| Accuracy | (TP + TN) / (TP + TN + FP + FN) | Proporsi keputusan benar |
| Precision | TP / (TP + FP) | Ketepatan saat sistem menyatakan cocok |
| Recall | TP / (TP + FN) | Kemampuan menemukan genuine |
| F1 | 2 × (P × R) / (P + R) | Keseimbangan precision dan recall |
| FAR | FP / (FP + TN) | Impostor yang salah diterima |
| FRR | FN / (FN + TP) | Genuine yang salah ditolak |
| EER | Titik saat FAR = FRR | Ringkasan trade-off |
| SUS | 2,5 × [Σ(ganjil: x−1) + Σ(genap: 5−x)] | Skor usability 0–100 |

Sumber: Bolle et al. (2004); Brooke (1996), 2026.

Untuk perbandingan kondisi (misalnya terang vs redup), uji normalitas dilakukan terlebih dahulu. Bila data berdistribusi normal, digunakan uji t berpasangan atau ANOVA. Bila tidak, digunakan Wilcoxon atau Friedman. Untuk perbandingan keputusan benar/salah pada pasangan data yang sama, digunakan uji McNemar. Taraf signifikansi yang dipakai adalah 0,05. Semua uji dilaporkan dengan effect size bila memungkinkan.

## 3.11 Etika Penelitian

Penelitian ini melibatkan data biometrik siswa, sehingga etika penelitian menjadi bagian yang tidak terpisahkan. Sebelum pengambilan data, peneliti meminta izin kepada kepala sekolah dan menjelaskan tujuan, manfaat, risiko, dan mekanisme penarikan data. Untuk siswa di bawah umur, persetujuan diberikan oleh orang tua/wali, disertai asent dari siswa. Peneliti tidak mengambil data siswa yang tidak memiliki persetujuan.

Data wajah disimpan dalam bentuk embedding dan metadata kondisi. Foto mentah tidak disimpan setelah ekstraksi. Identitas siswa dalam dataset diganti dengan kode peserta. Kunci pemetaan kode ke identitas disimpan terpisah dan hanya dapat diakses peneliti. Data dilaporkan secara agregat, tanpa menampilkan wajah atau nama siswa. Setelah penelitian selesai, data dihapus sesuai kebijakan retensi kampus dan sekolah.

Peneliti juga menghindari klaim yang berlebihan. Sistem belum memiliki liveness detection, sehingga tidak dapat menjamin bahwa wajah yang dipindai adalah orang hidup. Sistem juga belum diuji pada skala seluruh sekolah. Keterbatasan ini ditulis secara eksplisit agar pembaca tidak menyimpulkan lebih dari yang didukung data. Penggunaan AI dalam penyusunan dokumen, bila ada, diungkapkan sesuai kebijakan kampus.

## 3.12 Jadwal Penelitian

Tabel 3.5 menyajikan rencana jadwal penelitian selama enam bulan. Jadwal aktual dapat berbeda dan disesuaikan dengan kalender akademik.

Tabel 3.5 Rencana jadwal penelitian

| Bulan | Kegiatan | Keluaran |
|---|---|---|
| 1 | Studi pendahuluan, observasi, wawancara | Proposal dan daftar kebutuhan |
| 2 | Perancangan dan penyiapan lingkungan | ERD, API, prototipe awal |
| 3 | Implementasi fitur inti | Autentikasi, master data, jadwal, sesi |
| 4 | Implementasi wajah, kartu, laporan | Fitur wajah dan ekspor |
| 5 | Pengujian fungsional, akurasi, usability | Data hasil pengujian |
| 6 | Analisis, revisi, dan penyusunan laporan | Draf skripsi |

Sumber: disusun penulis, 2026.

# BAB IV HASIL DAN PEMBAHASAN

## 4.1 Gambaran Umum Objek Penelitian

SMPI Bina Cendekia Aqwam adalah sekolah menengah pertama yang menyelenggarakan kegiatan belajar mengajar dalam beberapa rombongan belajar. Proses absensi yang berjalan melibatkan guru, wali kelas, dan tenaga administrasi. Kebutuhan utama sekolah adalah pencatatan kehadiran yang cepat, rekap yang mudah, dan bukti yang dapat ditelusuri ketika terjadi perbedaan data. Kebutuhan tersebut tidak hanya berlaku untuk kehadiran siswa, tetapi juga untuk kehadiran guru dan peserta ujian.

Prototipe yang dikembangkan pada penelitian ini berupa aplikasi web yang dapat diakses melalui peramban ponsel. Aplikasi memiliki dua peran utama, yaitu Admin dan Guru. Admin mengelola data induk dan konfigurasi, sedangkan Guru mencatat kehadiran pada kelas yang diampu. Sistem juga menyediakan halaman absensi wajah, absensi ujian, absensi guru, kartu pelajar, kartu ujian, dan laporan.

Pada snapshot penelitian, repositori memiliki 84 route API unik, 18 tabel basis data, 11 migrasi, 24 halaman Next.js, 16 komponen, 5 hook, 113 fungsi tes backend, 15 tes unit frontend, dan 38 tes Playwright. Angka-angka ini merupakan data statis yang menggambarkan ukuran artefak, bukan bukti kualitas. Tabel 4.1 merangkum snapshot tersebut.

Tabel 4.1 Data statis snapshot penelitian

{{SNAPSHOT}}

Sumber: analisis statis repositori, 23 November 2026.

Snapshot diambil pada commit `f821ab1` dengan 80 berkas yang belum di-commit. Karena itu, angka dapat berubah bila penelitian dilanjutkan pada commit lain. Untuk reproduksibilitas, peneliti perlu mencatat commit dan tanggal snapshot pada lampiran. Perbedaan angka antara dokumen ini dan repositori di masa depan harus dijelaskan, bukan diabaikan.

## 4.2 Analisis Kebutuhan

Analisis kebutuhan menghasilkan kebutuhan fungsional dan non-fungsional. Kebutuhan fungsional dikelompokkan menjadi tiga belas modul: autentikasi dan akun, master data, foto siswa, jadwal, ujian, sesi absensi, absensi siswa, absensi wajah, absensi guru, absensi ujian, kartu, laporan, dan dashboard. Setiap modul memiliki aktor, aturan bisnis, dan bukti uji.

Tabel 4.2 Ringkasan kebutuhan fungsional per modul

| Modul | Kebutuhan utama | Aktor | Status |
|---|---|---|---|
| Autentikasi | Login, refresh, logout, profil, ganti password | Admin, Guru | Terimplementasi |
| Master data | Tahun ajaran, user, guru, mapel, rombel, siswa | Admin | Terimplementasi |
| Foto siswa | Unggah, validasi, akses terlindungi | Admin | Terimplementasi |
| Jadwal | KBM mingguan, rombel gabungan, istirahat, konflik | Admin | Terimplementasi |
| Ujian | Periode, jadwal, pengawas | Admin | Terimplementasi |
| Sesi absensi | Buka, tutup, buka kembali | Guru, Admin | Terimplementasi |
| Absensi siswa | QR, NISN, manual, status, keterlambatan | Guru, Admin | Terimplementasi |
| Absensi wajah | Enrollment, verifikasi, bulk, scan, record | Admin, Guru | Terimplementasi |
| Absensi guru | Check-in/out, jaringan sekolah, rekap | Guru, Admin | Terimplementasi |
| Absensi ujian | Peserta, pencatatan oleh pengawas | Guru, Admin | Terimplementasi |
| Kartu | Kartu pelajar dan kartu ujian CR80 | Admin | Terimplementasi |
| Laporan | Harian, KBM, ujian, PDF/XLSX | Admin | Terimplementasi |
| Dashboard | Ringkasan data dan log terbaru | Admin | Terimplementasi |

Sumber: analisis kode dan dokumentasi, 2026.

Kebutuhan non-fungsional mencakup performa, keamanan, privasi, usability, reliabilitas, kompatibilitas, dan pemeliharaan. Beberapa target diambil dari dokumen PRD internal, misalnya P95 scan wajah di bawah 1,5 detik, submit 30 siswa di bawah 2 detik, dan frame scan maksimum 640 px. Target tersebut belum diukur ulang pada penelitian ini, sehingga statusnya “dokumentasi internal”. Tabel lengkap kebutuhan non-fungsional ada pada Lampiran A.

Salah satu temuan penting pada analisis kebutuhan adalah perbedaan antara kebutuhan “cepat” dan kebutuhan “benar”. Guru menginginkan absensi selesai dalam hitungan menit, tetapi kesalahan mengenali wajah dapat menyebabkan siswa lain tercatat hadir. Sistem ini menjawab ketegangan tersebut dengan dua mekanisme: (a) hasil wajah grup hanya menjadi preview sampai guru menekan tombol kirim, dan (b) record bulk hanya mencatat siswa yang dipilih. Mekanisme ini menambah satu langkah, tetapi mengurangi risiko kesalahan yang tidak terkoreksi.

## 4.3 Arsitektur dan Tech Stack

Arsitektur sistem terdiri atas empat lapisan: klien, reverse proxy, aplikasi, dan data. Klien adalah peramban pada ponsel atau laptop. Reverse proxy adalah nginx yang menyatukan origin frontend dan backend. Lapisan aplikasi terdiri atas Next.js dan FastAPI. Lapisan data terdiri atas PostgreSQL dengan pgvector, serta volume penyimpanan foto. Model YuNet dan SFace berada di sisi backend dan dijalankan pada CPU. Gambar 4.1 menyajikan topologi deployment.

![Gambar 4.1 Topologi deployment Docker Compose](assets/fig_deployment.png)

Pemisahan frontend dan backend dipilih agar kontrak API dapat diuji secara independen. Frontend menggunakan TanStack Query untuk mengelola state server, sehingga data sesi, daftar siswa, dan log absensi dapat diperbarui tanpa memuat ulang halaman. Backend menggunakan SQLAlchemy dan Pydantic untuk memisahkan model basis data dari schema API. Pemisahan ini memudahkan perubahan internal tanpa mengubah kontrak eksternal.

Tabel 4.3 menyajikan tech stack yang digunakan beserta versinya.

Tabel 4.3 Tech stack sistem

{{STACK}}

Sumber: `requirements*.txt`, `package.json`, `package-lock.json`, dan `docker-compose.yml`, 2026.

Pemilihan teknologi mempertimbangkan keterbatasan lingkungan sekolah. FastAPI dipilih karena ringan, memiliki dokumentasi OpenAPI otomatis, dan mudah dijalankan di container. Next.js dengan Pages Router dipilih karena proyek tidak menggunakan React Server Components dan ingin menjaga pemisahan client-server. PostgreSQL dipilih karena mendukung pgvector, sehingga penyimpanan embedding dan data relasional berada pada satu basis data. OpenCV dipilih karena menyediakan YuNet dan SFace dalam satu paket tanpa memerlukan runtime deep learning yang berat.

Namun, tech stack juga membawa konsekuensi. Next.js 16 dan React 18 memerlukan Node.js 20.9 atau lebih baru. OpenCV headless membutuhkan `libgomp1` pada image Debian. Model SFace berukuran sekitar 37 MB, sehingga image backend lebih besar daripada image tanpa fitur wajah. Pengujian end-to-end menggunakan engine stub agar tidak mengunduh model dan tidak bergantung pada perangkat keras. Konsekuensi ini perlu dicatat dalam bab keterbatasan.

## 4.4 Model Data

Model data terdiri atas 18 tabel. Entitas inti adalah `users`, `teachers`, `students`, `rombels`, `subjects`, `schedule_events`, `attendance_sessions`, `daily_attendances`, `student_faces`, dan `face_audit_logs`. Entitas pendukung mencakup `academic_years`, `teacher_subjects`, `exam_periods`, `schedule_event_rombels`, `schedule_breaks`, `attendance_configs`, `teacher_attendances`, dan `event_attendances`.

Tabel 4.4 Ringkasan entitas data

{{ENTITIES}}

Sumber: `apps/backend/app/models.py` dan migrasi Alembic, 2026.

Beberapa keputusan pemodelan perlu dijelaskan. Pertama, `daily_attendances` memiliki kunci unik `(student_id, schedule_event_id, date)`. Kunci ini memungkinkan siswa tercatat pada beberapa jadwal dalam satu hari, tetapi hanya sekali per jadwal. Kedua, `attendance_sessions` memiliki kunci unik `(schedule_event_id, session_date)`, sehingga satu jadwal hanya memiliki satu sesi per tanggal. Ketiga, `student_faces` memiliki kolom `embedding vector(128)` dan indeks HNSW. Keempat, `face_audit_logs` tidak memiliki foreign key wajib ke siswa, sehingga riwayat tetap ada meskipun siswa dihapus.

Keputusan menyimpan `student_id` dan `student_name` pada audit log bersifat denormalisasi yang disengaja. Tujuannya adalah agar audit tetap dapat dibaca setelah siswa dihapus atau diubah namanya. Denormalisasi ini memiliki risiko inkonsistensi, tetapi nilainya lebih besar untuk kebutuhan audit biometrik. Pada penelitian lanjutan, perlu dipertimbangkan kebijakan retensi dan anonimisasi audit setelah jangka waktu tertentu.

## 4.5 API dan Kontrak Data

API terdiri atas 84 route unik. Sebaran metode disajikan pada Tabel 4.5, sedangkan ringkasan per router disajikan pada Tabel 4.6.

Tabel 4.5 Sebaran metode API

{{ROUTE_METHODS}}

Sumber: ekstraksi AST dari `apps/backend/app/api/*.py`, 2026.

Tabel 4.6 Ringkasan route per router

{{ROUTES_SUMMARY}}

Sumber: ekstraksi AST dari `apps/backend/app/api/*.py`, 2026.

Kontrak API menggunakan JSON untuk sebagian besar endpoint dan multipart/form-data untuk unggahan foto, enrollment wajah, verifikasi wajah, dan scan frame. Endpoint absensi wajah mengembalikan status HTTP 200 meskipun wajah tidak cocok, dengan field `matched` dan `reason`. Keputusan ini diambil agar antarmuka dapat membedakan “gagal karena input” (422), “engine tidak siap” (503), dan “tidak cocok” (200). Pembedaan ini penting untuk pengalaman pengguna: pengguna perlu tahu apakah harus mencoba lagi, memperbaiki pencahayaan, atau menghubungi admin.

Namun, kontrak API memiliki beberapa keterbatasan. Belum ada versi API eksplisit selain prefix `/api/v1`. Belum ada rate limiting pada login. Refresh token belum memiliki mekanisme pencabutan di server. Access token disimpan di localStorage, yang rentan terhadap XSS. Keterbatasan ini bukan berarti sistem tidak dapat digunakan, tetapi perlu menjadi agenda perbaikan sebelum deployment produksi.

## 4.6 Implementasi Fitur

### 4.6.1 Autentikasi dan Otorisasi

Autentikasi dimulai dengan login username dan password. Password diverifikasi dengan bcrypt. Bila valid, server membuat access token JWT dan refresh token. Access token berumur 30 menit, refresh token 7 hari. Refresh token dikirim sebagai cookie HttpOnly, Secure, dan SameSite Lax. Logout menghapus cookie. Endpoint `/auth/me` mengembalikan data pengguna aktif.

Otorisasi dilakukan melalui dependency `current_user` dan `require_admin`. Pada level query, guru dibatasi pada jadwal yang diampu. Contohnya, daftar sesi harian hanya menampilkan sesi dari jadwal guru tersebut. Pada absensi guru, terdapat pemeriksaan jaringan sekolah. Bila permintaan berasal dari luar jaringan, server mengembalikan 403 dengan pesan yang menjelaskan bahwa absensi hanya dapat dilakukan dari WiFi sekolah.

### 4.6.2 Master Data dan Foto Siswa

Master data mencakup tahun ajaran, user, guru, mata pelajaran, rombel, dan siswa. Setiap resource memiliki endpoint list, create, update, dan delete, dengan soft delete atau penonaktifan pada resource tertentu. Daftar mendukung pagination, pencarian, dan filter. Foto siswa diunggah melalui endpoint terpisah, divalidasi format dan ukurannya, lalu di-re-encode menjadi JPEG. Foto diakses melalui endpoint terlindungi, bukan URL publik.

Pemisahan unggah foto dari penyimpanan profil memiliki alasan. Pertama, foto berukuran besar tidak membebani payload JSON profil. Kedua, validasi gambar dapat dilakukan secara khusus. Ketiga, foto dapat diganti tanpa mengubah data siswa. Namun, pemisahan ini juga berarti frontend harus menangani dua permintaan: menyimpan profil, lalu mengunggah foto. Bila unggah foto gagal, profil tetap tersimpan dan pengguna diberi pesan bahwa foto gagal diunggah.

### 4.6.3 Jadwal dan Sesi Absensi

Jadwal KBM disimpan sebagai `schedule_events` dengan tipe `KBM`. Setiap jadwal memiliki hari, jam mulai, jam selesai, rombel, mata pelajaran, dan guru. Satu jadwal dapat mencakup beberapa rombel melalui tabel `schedule_event_rombels`. Validasi menolak jadwal yang bertabrakan pada rombel atau guru yang sama. Jadwal ujian menggunakan tipe `EXAM`, memiliki tanggal, dan harus berada dalam periode ujian.

Sesi absensi dibuka untuk satu jadwal pada tanggal hari ini. Sistem memeriksa apakah jadwal aktif, apakah guru berhak, dan apakah sesi sudah ada. Bila sesi sudah ada dan tertutup, sesi dibuka kembali. Bila belum ada, sesi baru dibuat. Operasi ini idempotent. Penutupan sesi mengisi `closed_at` dan `closed_by`. Selama sesi tertutup, pencatatan ditolak dengan 422.

### 4.6.4 Absensi Siswa

Absensi siswa dapat dicatat melalui QR UUID, NISN, atau pilihan manual. Server memvalidasi bahwa siswa aktif dan berada pada rombel jadwal. Status dihitung dari waktu server. Bila waktu check-in melebihi jam mulai jadwal ditambah 10 menit, status menjadi `TERLAMBAT`; selain itu `HADIR`. Untuk absen pulang, status dapat ditentukan secara eksplisit. Record disimpan dengan sumber pencatatan, misalnya `FACE` untuk verifikasi wajah.

Idempotensi ditangani dengan kunci unik dan penanganan `IntegrityError`. Bila dua permintaan datang bersamaan, salah satu akan gagal pada level basis data, lalu sistem membaca record yang sudah ada dan mengembalikannya dengan `already_recorded: true`. Pendekatan ini lebih aman daripada memeriksa keberadaan record lalu menyisipkan, karena pemeriksaan saja dapat mengalami race condition.

### 4.6.5 Enrollment dan Verifikasi Wajah

Enrollment wajah dilakukan oleh admin. Admin dapat mengambil 1–5 foto melalui kamera atau memilih berkas. Setiap foto harus mengandung tepat satu wajah. Server mengekstrak embedding, memeriksa duplikasi, dan menyimpan template. Bila satu foto gagal, foto lain tetap dapat disimpan. Bila tidak ada foto yang valid, permintaan ditolak. Setiap enrollment dicatat pada `face_audit_logs`.

Verifikasi wajah dapat dilakukan dengan satu foto atau dengan frame kamera. Kandidat dibatasi pada siswa aktif di rombel sesi. Server menghitung cosine distance, mengagregasi per siswa, dan memeringkat kandidat. Keputusan mengikuti threshold dan margin. Bila cocok, record absensi dibuat dengan sumber `FACE` dan similarity yang dibulatkan. Bila tidak cocok atau ambigu, tidak ada record yang dibuat.

Absensi wajah grup menggunakan alur preview. Server mendeteksi semua wajah, mencocokkan masing-masing, dan mengembalikan status per wajah. Antarmuka mengakumulasi siswa yang cocok ke dalam daftar sementara. Guru dapat menghapus siswa yang salah terdeteksi. Data baru dikirim ke endpoint record-bulk setelah guru menekan tombol kirim dan mengonfirmasi. Alur ini memisahkan “melihat” dari “mencatat”, sehingga guru memiliki kendali akhir.

### 4.6.6 Absensi Guru

Absensi guru hanya tersedia pada hari guru memiliki jadwal KBM. Check-in diizinkan sampai jam kelas terakhir selesai. Status `TERLAMBAT` diberikan bila check-in melewati jam mulai kelas pertama ditambah 10 menit. Check-out baru diizinkan setelah jam kelas terakhir selesai. Server juga memeriksa apakah permintaan berasal dari jaringan sekolah. Waktu selalu diambil dari server, bukan dari klien.

Validasi jaringan sekolah menggunakan CIDR. Bila `SCHOOL_NETWORK_CIDRS` diisi, daftar tersebut yang dipakai. Bila kosong, server menurunkan jaringan dari `SCHOOL_HOST_IP` dan prefix, atau dari header Host bila berupa alamat privat. Header `X-Real-IP` hanya dipercaya bila peer langsung adalah proxy tepercaya. Header `X-Device-IP` hanya dipercaya bila alamat yang dilihat server bukan alamat publik. Aturan ini mengurangi risiko spoofing, tetapi tidak menghilangkannya sepenuhnya bila konfigurasi jaringan salah.

### 4.6.7 Absensi Ujian, Kartu, dan Laporan

Absensi ujian menggunakan `event_attendances` dengan kunci unik `(schedule_event_id, student_id)`. Daftar peserta diambil dari siswa aktif pada rombel jadwal. Hanya pengawas atau admin yang dapat melihat dan mencatat. Kartu ujian berlaku untuk seluruh mata pelajaran dalam periode, bukan per mata pelajaran. QR pada kartu berisi UUID siswa.

Kartu pelajar dan kartu ujian dibuat sebagai PDF CR80 dua sisi. Kartu memuat foto bila tersedia; bila tidak, kartu menampilkan inisial. Ekspor batch dibatasi 500 kartu. Laporan menyediakan tiga jenis: harian, KBM/kelas, dan ujian. Setiap laporan memiliki filter dan ringkasan status. Ekspor PDF menggunakan ReportLab, sedangkan ekspor XLSX menggunakan openpyxl. Laporan hanya memuat record yang tercatat; siswa tanpa record tidak otomatis dianggap alpa.

## 4.7 Implementasi Algoritma

### 4.7.1 Deteksi dan Quality Gate

Deteksi wajah menggunakan YuNet. Citra BGR diperkecil bila ukuran terbesarnya melebihi `det_size`, lalu dideteksi. Hasil deteksi dipetakan kembali ke ukuran asli. Bila tidak ada wajah, sistem mencoba rotasi 90, 180, dan 270 derajat. Setiap baris deteksi berisi kotak, lima landmark, dan skor. Quality gate memeriksa ukuran kotak, skor deteksi, pose, tepi citra, ketajaman, dan kecerahan.

Ketajaman dihitung dari variansi Laplacian pada area wajah grayscale. Rumusnya dapat dituliskan sebagai berikut.

```text
sharpness = variance( Laplacian(gray_face) )
```

Nilai ambang berbeda untuk enrollment, verifikasi, dan bulk. Enrollment memakai ambang 8, verifikasi 60, dan bulk 30. Perbedaan ini mencerminkan kompromi antara kemudahan pendaftaran dan ketatnya verifikasi. Pada penelitian ini, ambang tersebut belum dikalibrasi ulang dengan data lapangan, sehingga menjadi salah satu variabel yang perlu diuji.

### 4.7.2 Embedding dan Pencocokan

Wajah yang lolos quality gate diselaraskan dengan lima landmark, lalu diproses oleh SFace menjadi vektor 128 dimensi. Vektor dinormalisasi L2. Template disimpan bersama hash SHA-256 dari embedding float32. Deduplikasi dilakukan dengan membandingkan hash dan cosine similarity terhadap template yang sudah ada. Ambang deduplikasi adalah 0,99.

Pencocokan menggunakan cosine distance. Untuk setiap siswa, sistem mengambil jarak minimum di antara template miliknya. Siswa kemudian diurutkan berdasarkan jarak tersebut. Dua kandidat teratas dipakai untuk keputusan. Bila similarity kandidat teratas di bawah 0,4, hasilnya `NO_MATCH`. Bila selisih similarity kandidat teratas dan kedua di bawah 0,05, hasilnya `AMBIGUOUS`. Selain itu, hasilnya `MATCHED`.

Pseudocode keputusan dapat dituliskan sebagai berikut.

```text
best = min(distance(template, query)) per student
rank = sort(best ascending)
if rank empty: return NO_ENROLLED_FACES
if 1 - rank[0].distance < threshold: return NO_MATCH
if len(rank) > 1 and (rank[0].similarity - rank[1].similarity) < margin:
    return AMBIGUOUS
return MATCHED(rank[0].student)
```

Algoritma ini mengatasi masalah margin antar-template yang sering muncul pada sistem dengan banyak template per siswa. Dengan agregasi per siswa, dua template milik siswa yang sama tidak dianggap sebagai dua kandidat. Namun, agregasi `MIN` membuat indeks HNSW tidak dapat dipakai secara langsung untuk seluruh proses. Sistem mengambil top-k baris terlebih dahulu, lalu mengagregasi. Nilai k dihitung dari limit dikali maksimum template per siswa.

### 4.7.3 Bulk Attendance dan Deduplikasi

Pada absensi grup, satu foto dapat menghasilkan banyak wajah. Setiap wajah diproses secara independen. Wajah yang gagal quality gate diberi status `LOW_QUALITY`. Wajah yang tidak cocok diberi status `NO_MATCH`. Wajah yang ambigu diberi status `AMBIGUOUS`. Wajah yang cocok tetapi siswa yang sama sudah muncul pada wajah lain diberi status `DUPLICATE`. Hanya wajah dengan status `MATCHED` yang dapat dipilih untuk dicatat.

Deduplikasi siswa dilakukan dengan memilih wajah yang memiliki similarity tertinggi untuk setiap siswa. Wajah lain dengan siswa yang sama ditandai `DUPLICATE`. Pada tahap record, server memvalidasi ulang bahwa siswa aktif dan berada di rombel jadwal. Validasi ulang ini penting karena data dapat berubah antara preview dan submit. Record disimpan dalam satu transaksi; bila satu gagal, seluruh transaksi dibatalkan.

### 4.7.4 Keterlambatan dan Idempotensi

Status keterlambatan dihitung dari waktu server. Jam mulai jadwal ditambah toleransi 10 menit menjadi batas. Bila check-in melewati batas, status `TERLAMBAT`. Bila tidak, status `HADIR`. Waktu disimpan dalam UTC dan ditampilkan dalam Asia/Makassar. Pendekatan ini menghindari perbedaan zona waktu antara server, peramban, dan perangkat guru.

Idempotensi menggunakan kunci unik `(student_id, schedule_event_id, date)`. Bila record sudah ada dan memiliki `check_in_time`, sistem mengembalikan record tersebut dengan `already_recorded: true`. Bila dua permintaan bersamaan, salah satu akan mengalami `IntegrityError`; sistem menangkap error tersebut, membaca record yang sudah ada, dan mengembalikannya. Pendekatan ini memastikan tidak ada record ganda meskipun pengguna menekan tombol berulang kali.

### 4.7.5 Guidance Kamera

Halaman enrollment dan absensi wajah menggunakan panduan kamera realtime. Panduan dijalankan di peramban dengan MediaPipe Face Detector (BlazeFace). Detektor dimuat secara lazy, mencoba GPU lalu CPU. Panduan mengevaluasi jumlah wajah, rasio lebar wajah, posisi tengah, tepi bingkai, roll, yaw proxy, kecerahan, dan ketajaman. State yang dihasilkan meliputi `no_face`, `multiple_faces`, `too_far`, `too_close`, `off_center`, `face_cropped`, `tilted`, `too_dark`, `too_bright`, `blurry`, dan `ready`.

Panduan menggunakan histeresis agar pesan tidak berkedip. State `ready` dipertahankan sekitar 500 ms, perubahan state ditunda sekitar 200 ms, dan override manual diberikan setelah 6 detik bila panduan tidak tersedia. Histeresis ini penting pada kamera ponsel yang frame-nya bergetar. Tanpa histeresis, pengguna akan melihat pesan yang berubah terus-menerus dan sulit memotret.

## 4.8 Hasil Pengujian Fungsional

Pengujian fungsional pada snapshot menghasilkan data statis berupa 113 fungsi tes backend, 15 tes unit frontend, dan 38 tes Playwright. Tes tersebut mencakup autentikasi, master data, absensi harian, absensi wajah, absensi guru, absensi ujian, kartu, laporan, dan navigasi. Namun, penelitian ini belum menjalankan seluruh tes pada lingkungan bersih dan belum mencatat tingkat kelulusan secara formal. Karena itu, Tabel 4.7 disajikan sebagai template hasil, bukan hasil final.

Tabel 4.7 Template hasil pengujian fungsional

| Kelompok | Jumlah skenario | Lulus | Gagal | Belum diuji | Catatan |
|---|---|---|---|---|---|
| Autentikasi dan otorisasi | 3 | — | — | — | Isi setelah eksekusi |
| Master data dan foto | 4 | — | — | — | Isi setelah eksekusi |
| Jadwal dan sesi | 5 | — | — | — | Isi setelah eksekusi |
| Absensi siswa | 5 | — | — | — | Isi setelah eksekusi |
| Absensi wajah | 8 | — | — | — | Isi setelah eksekusi |
| Absensi guru dan ujian | 4 | — | — | — | Isi setelah eksekusi |
| Kartu dan laporan | 3 | — | — | — | Isi setelah eksekusi |

Sumber: template penelitian, 2026.

Skenario lengkap ada pada Lampiran E. Setiap skenario memiliki hasil yang diharapkan dan bukti yang harus disimpan. Bukti dapat berupa tangkapan layar, log server, berkas PDF/XLSX, atau hasil tes otomatis. Tanpa bukti, status tidak boleh diisi “lulus”.

## 4.9 Hasil Pengujian Akurasi Wajah

Pengujian akurasi wajah belum dilakukan pada snapshot ini karena dataset wajah belum tersedia di repositori. Folder sampel wajah kosong, dan tidak ada data siswa yang boleh dipakai tanpa persetujuan. Oleh karena itu, Tabel 4.8 disajikan sebagai template. Angka pada tabel tidak boleh diisi sebelum data terkumpul.

Tabel 4.8 Template hasil akurasi verifikasi wajah

| Metrik | Nilai | Keterangan |
|---|---|---|
| Jumlah siswa | — | Minimal 30 |
| Jumlah citra enrollment | — | 5 per siswa |
| Jumlah citra uji | — | 10 per siswa |
| TP | — | Genuine diterima |
| TN | — | Impostor ditolak |
| FP | — | Impostor diterima |
| FN | — | Genuine ditolak |
| Accuracy | — | (TP+TN)/total |
| FAR | — | FP/(FP+TN) |
| FRR | — | FN/(FN+TP) |
| EER | — | Dari kurva FAR-FRR |
| Latensi p95 | — | Milidetik |

Sumber: template penelitian, 2026.

Data yang sudah tersedia hanyalah angka dari dokumentasi internal: SFace sekitar 187 ms per frame pada CPU, target scan 1,5–2,5 FPS, dan target P95 di bawah 1,5 detik. Angka tersebut belum diverifikasi ulang dan tidak boleh diperlakukan sebagai hasil penelitian. Untuk keperluan skripsi, peneliti harus mengukur ulang pada perangkat dan jaringan yang sama dengan lokasi penelitian.

Analisis akurasi perlu mempertimbangkan distribusi skor, bukan hanya nilai rata-rata. Dua sistem dengan accuracy sama dapat memiliki distribusi FAR/FRR yang berbeda. Oleh karena itu, penelitian ini menyarankan penyajian histogram skor genuine dan impostor, kurva ROC/DET, dan tabel confusion matrix pada beberapa threshold. Dengan cara ini, pembaca dapat melihat trade-off yang terjadi.

## 4.10 Hasil Pengujian Usability

Pengujian usability juga belum dilakukan. Tabel 4.9 disajikan sebagai template. Responden yang disarankan adalah 15–25 guru/admin. Setiap responden mengerjakan empat tugas dan mengisi SUS. Skor SUS dihitung dengan rumus pada Subbab 3.10.

Tabel 4.9 Template hasil usability

| Aspek | Target | Hasil | Catatan |
|---|---|---|---|
| Keberhasilan tugas | ≥ 90% | — | Isi setelah uji |
| Waktu absensi 30 siswa | < 5 menit | — | Isi setelah uji |
| Skor SUS rata-rata | ≥ 68 | — | Interpretasi “baik” |
| Error kamera/izin | < 5% sesi | — | Isi setelah uji |
| Koreksi/manual | < 10% siswa | — | Isi setelah uji |

Sumber: template penelitian, 2026.

Target usability diambil dari PRD internal dan literatur SUS. Target tersebut bersifat operasional, bukan angka mutlak. Bila hasil di bawah target, analisis harus melihat penyebabnya: apakah karena masalah antarmuka, kualitas kamera, jaringan, atau kebiasaan pengguna. Komentar kualitatif dari responden sama pentingnya dengan skor.

## 4.11 Keamanan dan Privasi

Tabel 4.10 merangkum kontrol keamanan dan privasi yang terimplementasi serta yang masih menjadi catatan.

Tabel 4.10 Checklist keamanan dan privasi

| Kontrol | Status | Bukti/catatan |
|---|---|---|
| Password di-hash bcrypt | Sesuai | `security.py` |
| JWT access + refresh | Sesuai | `auth.py` |
| RBAC Admin/Guru | Sesuai | `deps.py`; tes otorisasi |
| Validasi unggahan gambar | Sesuai | `core/face.py`; `students.py` |
| Foto wajah mentah tidak disimpan | Sesuai | Hanya embedding |
| Audit enrollment/purge | Sesuai | `face_audit_logs` |
| Pembatasan kandidat per rombel | Sesuai | `candidate_student_ids` |
| Access token di localStorage | Sebagian | Risiko XSS |
| Rate limiting login | Belum | Perlu ditambahkan |
| Pencabutan refresh token | Belum | Perlu daftar token |
| Liveness/anti-spoof | Belum | Di luar cakupan |
| Enkripsi at-rest | Sebagian | Bergantung infrastruktur |
| Persetujuan orang tua | Proses | Perlu kebijakan sekolah |
| Retensi data | Sebagian | Endpoint purge ada, kebijakan belum |

Sumber: analisis kode dan dokumen, 2026.

Sistem telah mengambil langkah penting dengan tidak menyimpan foto wajah mentah. Namun, embedding tetap merupakan data biometrik. Bila penyerang mendapatkan akses ke basis data, ia dapat mencoba mencocokkan wajah tanpa memiliki foto asli. Oleh karena itu, kontrol akses basis data, enkripsi disk, dan audit akses tetap diperlukan. Selain itu, sistem belum memiliki liveness detection, sehingga foto cetak atau layar dapat berpotensi lolos. Keterbatasan ini harus dinyatakan terbuka.

## 4.12 Pembahasan

Hasil analisis menunjukkan bahwa sistem telah mencakup rantai proses absensi yang cukup lengkap: dari master data, jadwal, sesi, pencatatan, hingga laporan. Kekuatan utama sistem terletak pada pemisahan sesi per jadwal dan tanggal. Keputusan ini menyelesaikan masalah data tercampur antar guru yang sering muncul pada sistem absensi sederhana. Kekuatan kedua adalah pemisahan preview dan record pada absensi wajah grup. Pemisahan ini memberikan kendali kepada guru dan mengurangi risiko kesalahan yang langsung tersimpan.

Dari sisi algoritma, pemilihan YuNet dan SFace sejalan dengan kebutuhan sistem yang harus berjalan di CPU tanpa GPU. YuNet memberikan deteksi cepat, sedangkan SFace memberikan embedding ringkas. Namun, pemilihan model bukan jaminan akurasi. Threshold 0,4 dan margin 0,05 masih merupakan titik awal yang perlu dikalibrasi. Literatur menunjukkan bahwa threshold optimal bergantung pada data, model, dan karakteristik pengguna. Oleh karena itu, penelitian ini tidak mengklaim bahwa threshold tersebut optimal.

Kontribusi metodologis penelitian ini adalah penggabungan evaluasi akurasi biometrik dengan evaluasi usability dan privasi. Banyak penelitian sistem absensi wajah berhenti pada pengujian fungsional atau akurasi model. Padahal, sistem absensi adalah sistem sosioteknis: keberhasilannya ditentukan oleh interaksi guru, kualitas kamera, jaringan, kebijakan sekolah, dan kepercayaan pengguna. Dengan mengevaluasi beberapa dimensi, penelitian ini diharapkan memberikan gambaran yang lebih realistis.

Dari sisi privasi, keputusan menyimpan embedding saja merupakan langkah yang tepat, tetapi belum cukup. Kepatuhan UU PDP menuntut dasar pemrosesan yang sah, transparansi, pembatasan tujuan, retensi, dan hak subjek data. Sistem telah menyediakan purge template dan audit, tetapi kebijakan retensi dan persetujuan berada di luar kode. Penelitian lanjutan perlu melibatkan sekolah dan orang tua dalam merancang kebijakan tersebut.

Dari sisi rekayasa perangkat lunak, sistem memiliki modularitas yang baik: router per fitur, service layer, schema Pydantic, dan migrasi Alembic. Namun, masih ada utang teknis: access token di localStorage, belum ada rate limiting, belum ada pencabutan refresh token, dan dokumentasi yang belum sinkron. Utang teknis ini wajar pada prototipe, tetapi harus diselesaikan sebelum produksi. Tabel documentation drift pada Lampiran I merangkum perbedaan yang ditemukan.

## 4.13 Keterbatasan Penelitian

Penelitian ini memiliki beberapa keterbatasan yang perlu dinyatakan.

1. **Data empiris belum lengkap.** Dataset wajah dan responden usability belum tersedia pada snapshot. Angka akurasi, latensi, dan SUS pada dokumen ini masih berupa template.
2. **Skala terbatas.** Sistem dirancang untuk satu sekolah. Hasil belum tentu berlaku untuk sekolah lain dengan jumlah siswa, jaringan, atau perangkat yang berbeda.
3. **Tidak ada liveness detection.** Sistem belum dapat membedakan wajah hidup dari foto atau layar. Ini adalah risiko keamanan yang signifikan untuk absensi.
4. **Bias demografis belum diuji.** Kinerja across kelompok belum dianalisis secara sistematis. Pemakaian hijab, kacamata, dan variasi pencahayaan perlu diuji lebih lanjut.
5. **Threshold belum dikalibrasi.** Nilai 0,4 dan 0,05 adalah titik awal. Kalibrasi memerlukan data lapangan dan analisis FAR/FRR.
6. **Ketergantungan pada kualitas jaringan.** Absensi wajah mengirim frame ke server. Jaringan lambat dapat menurunkan FPS dan pengalaman pengguna.
7. **Keterbatasan dokumentasi.** Beberapa dokumen internal tidak sinkron dengan kode. Penelitian ini mengandalkan kode sebagai sumber kebenaran, tetapi tetap ada risiko interpretasi.
8. **Belum ada audit keamanan independen.** Checklist OWASP dan UU PDP bersifat self-assessment, bukan audit pihak ketiga.

# BAB V KESIMPULAN DAN SARAN

## 5.1 Kesimpulan

Berdasarkan analisis terhadap artefak, dokumentasi, dan rancangan evaluasi, dapat disimpulkan beberapa hal berikut.

1. Sistem informasi absensi siswa berbasis web mobile telah dirancang dan dibangun dengan cakupan fitur yang cukup lengkap, meliputi autentikasi dan RBAC, master data, foto siswa, jadwal KBM dan ujian, sesi absensi, absensi siswa, absensi wajah, absensi guru, absensi ujian, kartu pelajar, kartu ujian, laporan, dan dashboard. Pemodelan sesi absensi per jadwal dan tanggal menyelesaikan masalah pencampuran data antar guru pada rombel yang sama.

2. Verifikasi wajah diimplementasikan melalui pipeline YuNet–SFace. YuNet digunakan untuk mendeteksi wajah dan lima landmark, sedangkan SFace menghasilkan embedding 128 dimensi yang dinormalisasi. Pencocokan menggunakan cosine distance dengan agregasi minimum per siswa, threshold 0,4, dan margin 0,05. Kandidat dibatasi pada siswa aktif di rombel sesi. Hasil grup tidak langsung dicatat, tetapi melewati preview dan konfirmasi guru.

3. Kinerja verifikasi wajah belum dapat disimpulkan secara kuantitatif karena dataset dan pengukuran lapangan belum tersedia pada snapshot. Dokumen ini menyediakan protokol pengukuran yang mencakup FAR, FRR, EER, accuracy, precision, recall, F1, dan latensi. Angka yang berasal dari dokumentasi internal, seperti sekitar 187 ms per frame, belum diverifikasi ulang dan tidak boleh dianggap sebagai hasil penelitian.

4. Kualitas perangkat lunak dapat dinilai dari beberapa dimensi. Secara fungsional, sistem memiliki 84 route API, 18 tabel, dan 113 fungsi tes backend. Secara kegunaan, sistem menerapkan prinsip mobile-first, target sentuh 44 px, filter dalam modal, dan panduan kamera. Secara keamanan, sistem menggunakan bcrypt, JWT, RBAC, validasi unggahan, dan audit biometrik. Namun, masih terdapat keterbatasan berupa access token di localStorage, belum ada rate limiting, belum ada pencabutan refresh token, dan belum ada liveness detection.

5. Kepatuhan privasi telah dimulai dengan hanya menyimpan embedding, menyediakan purge template, membatasi kandidat, dan mencatat audit. Meskipun demikian, kepatuhan UU PDP memerlukan kebijakan persetujuan, retensi, dan tata kelola data yang melibatkan sekolah dan orang tua/wali. Implementasi teknis saja tidak cukup.

6. Rekomendasi perbaikan dapat dirumuskan dalam tiga prioritas. Prioritas pertama adalah keamanan dan privasi: rate limiting, pencabutan token, CSP, enkripsi at-rest, dan kebijakan retensi. Prioritas kedua adalah kualitas model: kalibrasi threshold, audit bias, dan liveness detection. Prioritas ketiga adalah pengalaman pengguna dan operasional: pengukuran latensi, monitoring, dan pengujian pada perangkat rendah.

## 5.2 Saran

Untuk penelitian lanjutan, disarankan beberapa hal berikut.

1. Melakukan pengumpulan dataset wajah yang terkendali dengan persetujuan orang tua/wali, lalu mengukur FAR, FRR, EER, dan latensi pada beberapa kondisi pencahayaan dan jarak.
2. Melakukan audit bias demografis, termasuk perbedaan kinerja berdasarkan jenis kelamin, pemakaian hijab, kacamata, dan warna kulit.
3. Menambahkan liveness detection sederhana, misalnya deteksi kedipan atau gerakan, untuk mengurangi risiko serangan presentasi.
4. Menguji sistem pada perangkat Android kelas menengah ke bawah dan jaringan sekolah yang sebenarnya.
5. Melakukan pengujian usability dengan jumlah responden yang memadai dan menganalisis komentar kualitatif, bukan hanya skor SUS.
6. Menyusun kebijakan retensi dan persetujuan biometrik bersama sekolah, serta mengevaluasi kepatuhan terhadap UU PDP.
7. Mengembangkan aplikasi mobile native hanya bila kebutuhan menuntut akses kamera yang lebih stabil atau mode offline; untuk saat ini, web mobile masih memadai.
8. Menyelesaikan utang teknis: rate limiting, pencabutan refresh token, pemindahan access token ke cookie HttpOnly, CSP, dan dokumentasi API yang sinkron dengan kode.

# DAFTAR PUSTAKA

Daftar pustaka berikut disusun dalam gaya APA 7. Regulasi disajikan dengan judul lengkap dan tahun, sedangkan sumber teknis disertai DOI atau URL bila tersedia. Sebelum naskah diserahkan, peneliti perlu memeriksa kembali ketersediaan DOI dan menyesuaikan gaya sitasi dengan pedoman kampus.

{{REFERENCES}}

# LAMPIRAN A MATRIKS FITUR

Lampiran ini memuat inventaris fitur yang diturunkan dari kode dan konfigurasi. Kolom “Status” membedakan fitur yang terimplementasi, yang hanya tersedia di web, dan yang masih direncanakan. Status ringkas: **Ya** = terimplementasi, **Web** = hanya tersedia di web, **Rencana** = belum diimplementasikan. Bukti uji rinci untuk setiap fitur tersedia pada sheet `01_Fitur` di workbook XLSX.

Tabel A.1 Matriks fitur sistem

{{FEATURES}}

Sumber: analisis kode, route, dan tes pada snapshot 23 November 2026.

Catatan: fitur F-39 adalah fitur antarmuka web; aplikasi mobile native, CBT, liveness, auto-close, dan offline pada F-40 belum diimplementasikan. Klaim “terimplementasi” berarti kode tersedia, bukan berarti seluruh skenario telah lulus pengujian lapangan.

# LAMPIRAN B MATRIKS ALGORITMA

Lampiran ini merangkum algoritma yang digunakan, input/output, parameter, sumber kode, dan risiko. Parameter numerik mengacu pada nilai default konfigurasi; nilai dapat berubah melalui variabel lingkungan.

Tabel B.1 Matriks algoritma dan parameter

{{ALGORITHMS}}

Sumber: `app/core/face.py`, `app/services/*.py`, `app/api/*.py`, dan konfigurasi frontend.

# LAMPIRAN C KEBUTUHAN NON-FUNGSIONAL

Tabel C.1 Kebutuhan non-fungsional

{{NFRS}}

Sumber: PRD internal, konfigurasi, dan analisis kode, 2026.

# LAMPIRAN D SKEMA DATA

Tabel D.1 Entitas dan kolom kunci

{{ENTITIES}}

Sumber: `apps/backend/app/models.py` dan migrasi Alembic 0001–0011.

# LAMPIRAN E API

Tabel E.1 Sebaran metode API

{{ROUTE_METHODS}}

Tabel E.2 Ringkasan route per router

{{ROUTES_SUMMARY}}

Sumber: ekstraksi AST dari `apps/backend/app/api/*.py`, 2026.

Daftar 84 route secara lengkap tersedia pada sheet `04_API` di workbook `Matriks_Data_Penelitian_Absensi_SMPI_Bina_Cendekia_Aqwam.xlsx`. Tabel di lampiran ini sengaja diringkas agar naskah tidak didominasi oleh daftar endpoint.

# LAMPIRAN F SKENARIO UJI BLACK-BOX

Tabel F.1 Skenario pengujian black-box

{{BLACKBOX}}

Sumber: disusun dari aturan bisnis dan tes yang tersedia, 2026.

Setiap skenario harus diisi status “Lulus”, “Gagal”, “Belum diukur”, atau “Blocked”. Bukti dapat berupa tangkapan layar, log, atau berkas hasil ekspor. Skenario yang gagal harus disertai catatan penyebab dan tindakan perbaikan.

# LAMPIRAN G INSTRUMEN SUS DAN PERSETUJUAN

## G.1 Kuesioner System Usability Scale

Tabel G.1 Pernyataan SUS

| No | Pernyataan | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| 1 | Saya ingin sering menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 2 | Saya merasa sistem ini terlalu rumit. | □ | □ | □ | □ | □ |
| 3 | Saya merasa sistem ini mudah digunakan. | □ | □ | □ | □ | □ |
| 4 | Saya membutuhkan bantuan teknis untuk menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 5 | Saya merasa fitur-fitur sistem ini berjalan dengan baik. | □ | □ | □ | □ | □ |
| 6 | Saya merasa terlalu banyak ketidakkonsistenan pada sistem ini. | □ | □ | □ | □ | □ |
| 7 | Saya membayangkan kebanyakan orang akan cepat belajar menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 8 | Saya merasa sistem ini sangat canggung untuk digunakan. | □ | □ | □ | □ | □ |
| 9 | Saya merasa percaya diri ketika menggunakan sistem ini. | □ | □ | □ | □ | □ |
| 10 | Saya perlu belajar banyak hal sebelum bisa menggunakan sistem ini. | □ | □ | □ | □ | □ |

Sumber: Brooke (1996), diterjemahkan ke bahasa Indonesia.

Keterangan skala: 1 = sangat tidak setuju, 2 = tidak setuju, 3 = netral, 4 = setuju, 5 = sangat setuju.

## G.2 Cara Menghitung Skor SUS

Untuk pernyataan ganjil (1, 3, 5, 7, 9), skor kontribusi = nilai − 1. Untuk pernyataan genap (2, 4, 6, 8, 10), skor kontribusi = 5 − nilai. Jumlahkan seluruh skor kontribusi, lalu kalikan 2,5. Rentang skor akhir adalah 0–100.

## G.3 Lembar Persetujuan Orang Tua/Wali

Saya yang bertanda tangan di bawah ini menyatakan bahwa saya adalah orang tua/wali dari siswa peserta penelitian. Saya telah menerima penjelasan mengenai tujuan, manfaat, risiko, dan mekanisme penelitian. Saya memahami bahwa data wajah akan diubah menjadi embedding dan foto mentah tidak akan disimpan. Saya memberikan persetujuan untuk pengambilan data wajah anak saya, dengan hak untuk menarik persetujuan kapan saja tanpa konsekuensi akademik.

Nama orang tua/wali: ______________________________

Nama siswa: ______________________________

Tanggal: ______________________________

Tanda tangan: ______________________________

## G.4 Lembar Asent Siswa

Saya telah diberi penjelasan tentang penelitian ini. Saya memahami bahwa wajah saya akan dipindai untuk keperluan penelitian dan bahwa saya dapat berhenti kapan saja. Saya bersedia ikut serta.

Nama siswa: ______________________________

Tanggal: ______________________________

Tanda tangan: ______________________________

# LAMPIRAN H REKOMENDASI JUDUL SKRIPSI

Tabel H.1 Rekomendasi judul dan pertimbangannya

{{TITLES}}

Sumber: disusun penulis berdasarkan cakupan artefak dan ketersediaan data, 2026.

Judul utama yang direkomendasikan adalah nomor 1 karena mencakup artefak, algoritma, dan evaluasi. Judul nomor 2 dan 4 lebih cocok bila peneliti ingin menekankan eksperimen akurasi. Judul nomor 3 lebih cocok untuk program studi Sistem Informasi yang menekankan proses bisnis. Judul nomor 5 cocok bila peneliti ingin memperdalam aspek hukum dan privasi. Judul nomor 6 cocok bila peneliti ingin menekankan usability dan metrik kinerja.

# LAMPIRAN I DAFTAR BUKU REFERENSI

Tabel I.1 Daftar buku referensi dan prioritas baca

{{BOOKS}}

Sumber: disusun penulis, 2026.

Daftar ini bukan daftar pustaka lengkap. Daftar pustaka lengkap ada pada bagian Daftar Pustaka dan mencakup artikel jurnal, regulasi, serta dokumentasi teknis. Buku pada tabel di atas dipilih karena relevan dengan metode, arsitektur, computer vision, usability, atau penulisan akademik.

# LAMPIRAN J TEMUAN DOCUMENTATION DRIFT

Tabel J.1 Perbedaan dokumentasi dan implementasi

{{DRIFT}}

Sumber: verifikasi silang dokumen dan kode, 23 November 2026.

Temuan ini penting untuk penelitian yang menggunakan repo sebagai objek. Dokumentasi tidak boleh dijadikan satu-satunya sumber klaim. Setiap klaim harus diverifikasi pada kode, konfigurasi, atau hasil uji. Temuan juga menunjukkan bahwa pemeliharaan dokumentasi perlu menjadi bagian dari proses pengembangan, bukan aktivitas akhir.

# LAMPIRAN K PETA SUMBER DATA

Tabel K.1 Peta sumber data utama

| Berkas | Isi | Bagian naskah |
|---|---|---|
| `apps/backend/app/core/face.py` | Deteksi, quality gate, embedding, fallback rotasi | BAB II, IV |
| `apps/backend/app/services/face_attendance.py` | Matching, bulk, record | BAB II, IV |
| `apps/backend/app/services/face_enrollment.py` | Enrollment, deduplikasi, audit | BAB IV |
| `apps/backend/app/services/attendance_records.py` | Status, idempotensi, sesi | BAB II, IV |
| `apps/backend/app/api/attendance.py` | Route sesi, absensi, wajah, ujian | BAB IV |
| `apps/backend/app/api/reports.py` | Laporan dan ekspor | BAB IV |
| `apps/backend/app/services/student_cards.py` | PDF CR80, QR | BAB II, IV |
| `apps/backend/app/api/teacher_attendance.py` | Absensi guru dan jaringan | BAB IV |
| `apps/backend/app/deps.py` | IP, CIDR, trust proxy | BAB IV |
| `apps/frontend/src/hooks/useAttendanceFaceScan.ts` | Scan frame, FPS, latensi | BAB IV |
| `apps/frontend/src/lib/face-guidance/*` | Panduan kamera, metrik | BAB II, IV |
| `apps/frontend/src/pages/attendance/face.tsx` | Alur absensi wajah | BAB IV |
| `docs/face-attendance.md` | Panduan operasional wajah | BAB II, IV |
| `docs/architecture_and_database_schema.md` | Skema dan aturan data | BAB II, IV |
| `docs/fastapi_endpoints_specification.md` | Spesifikasi API | BAB IV |
| `docs/prd-absensi-wajah-mobile-guru.md` | Target dan KPI | BAB III |
| `docs/prd-buka-tutup-sesi-absensi-mobile.md` | State machine sesi | BAB II |
| `docs/ANALISIS_InsightFace.md` | Analisis historis InsightFace | Lampiran J |
| `docker-compose.yml`, `nginx/default.conf` | Deployment | BAB IV |
| `requirements*.txt`, `package.json` | Tech stack | BAB IV |

Sumber: disusun penulis, 2026.

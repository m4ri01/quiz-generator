# Question Generator

Proyek Django untuk membuat soal dari materi PDF atau gambar yang diunggah pengguna. Konfigurasi pengembangan lokal menggunakan PostgreSQL.

Untuk memasang atau memperbarui aplikasi di VPS Ubuntu, ikuti [panduan deploy Ansible](deploy/README.md).

## Menjalankan di PowerShell

Gunakan environment Conda `rag` dengan Python 3.12. Pasang dependensi proyek.

```powershell
conda run -n rag python -m pip install -r requirements.txt
```

Isi `.env` dengan nama database, pengguna, dan kata sandi PostgreSQL yang sudah dibuat di server. Alamat bawaan adalah `127.0.0.1:5432`. Django membaca `.env` dari root proyek dan mengutamakan variabel environment yang sudah disetel.

Untuk instalasi baru, salin `.env.example` menjadi `.env` dan isi `DJANGO_SECRET_KEY` dengan hasil perintah berikut.

```powershell
conda run -n rag python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

Setelah `.env` diisi, jalankan pemeriksaan Django dan cek koneksi melalui daftar migrasi.

```powershell
conda run -n rag python manage.py check
conda run -n rag python manage.py showmigrations --database default
```

Untuk database pengembangan yang sudah disiapkan, terapkan migrasi dan buat akun admin. Admin dapat membuat akun pengguna dari menu **Users**.

```powershell
conda run -n rag python manage.py migrate
conda run -n rag python manage.py createsuperuser
```

Untuk membuat akun pengguna biasa dari PowerShell, ganti `nama_pengguna` lalu jalankan perintah ini. Kata sandi diminta dua kali dan tersembunyi saat diketik.

```powershell
conda run --no-capture-output -n rag python manage.py createuser nama_pengguna
```

Jalankan server pengembangan.

```powershell
conda run --no-capture-output -n rag python manage.py runserver
```

Buka <http://127.0.0.1:8000/login/> dan masuk dengan username dan kata sandi akun Django. Akun pengguna biasa menuju dashboard di `/`. Superuser dan akun staf yang punya izin menambahkan serta mengubah konfigurasi OpenRouter menuju `/settings/ai-provider/`.

## Dashboard dan materi

Dashboard menghitung materi dan paket soal milik akun yang sedang masuk. Rata-rata skor adalah rata-rata persentase benar dari semua percobaan yang sudah dikirim. Progres tiap paket menggunakan percobaan terakhir, berupa jumlah soal yang dijawab dibanding total soal pada percobaan tersebut. Paket yang belum pernah dikerjakan menampilkan jumlah soal saat ini dan status **Belum dimulai**.

Di `/materials/upload/`, satu materi dapat berisi beberapa PDF, JPEG, PNG, atau WebP dengan format yang berbeda. Seret atau pilih file, lalu tekan **Unggah materi**. Batasnya 10 MB per file. Gambar diperiksa dengan Pillow dan dibatasi 16 megapiksel. PDF diperiksa berdasarkan penanda format di awal dan akhir file. Penyimpanan lokal memakai `media/private/` dan nama berkas acak. Terapkan batas ukuran request yang sesuai di server produksi sebelum membuka fitur unggah.

Judul materi dan deskripsi singkat bisa diisi saat mengunggah. Judul maksimal 150 karakter dan deskripsi maksimal 300 karakter. Jika judul kosong, daftar memakai nama file pertama. Tanggal yang tampil adalah tanggal pertama materi diunggah.

Di **Materi saya**, pemilik dapat mengubah judul atau deskripsi, menambah file, atau mencentang file untuk dihapus. Sisakan minimal satu file per materi. Penghapusan materi meminta konfirmasi dan ikut menghapus file. Materi dan file sumber yang sudah dipakai paket soal dilindungi dari penghapusan. Daftar menampilkan 10 materi per halaman.

## Buat paket soal

Dari dashboard, buka **Buat paket soal**, pilih satu atau beberapa materi sendiri, lalu pilih template **Teori**, **Soal cerita**, atau **Studi kasus**. Setiap paket berisi 1–20 soal. Setiap soal punya empat pilihan, satu jawaban benar, dan pembahasan. Batas satu permintaan adalah 10 file dengan ukuran total 10 MB.

Pilih **Bahasa soal dan pilihan jawaban** serta **Bahasa penjelasan** secara terpisah. Keduanya mendukung Indonesia, Inggris, dan Jepang. Bahasa bawaan adalah Indonesia, termasuk untuk paket lama.

Generator menggunakan komponen `OpenAIChatGenerator` dari Haystack melalui endpoint OpenRouter. Model vision membaca PDF dan gambar. Model pembuat soal menerima ringkasan materi dan mengembalikan JSON terstruktur. Pilih model pembuat soal yang mendukung JSON Schema. `google/gemini-3.1-flash-lite` bisa dipakai untuk kedua kolom. File terpilih dikirim ke OpenRouter saat pengguna meminta pembuatan soal.

Saat pengguna membuat paket, modal menampilkan status sampai paket siap atau formulir menampilkan galat. Paket, sumber, soal, dan pilihan disimpan dalam satu transaksi setelah respons lolos validasi. Panggilan AI terjadi sebelum transaksi. Paket dapat dibuka dari dashboard.

Jika OpenRouter memotong ringkasan atau soal karena batas token, generator mencoba ulang tahap tersebut satu kali dengan batas lebih besar. Jika percobaan kedua masih terpotong, halaman meminta pengguna mengurangi materi atau jumlah soal sesuai tahap yang gagal.

## Latihan dan hasil

Buka paket dan pilih **Mulai latihan**. Setiap soal menerima satu pilihan jawaban. Kunci, penilaian, dan penjelasan hanya tersedia setelah pengguna menekan **Kirim semua jawaban**. Server menghitung nilai sebagai persentase jawaban benar dari jumlah soal pada percobaan tersebut. Soal kosong bernilai nol dan diberi label **Kosong** di halaman hasil, terpisah dari soal **Salah** dan **Benar**.

Tombol **Minta penjelasan** di halaman hasil memakai model pembuat soal di OpenRouter untuk menjelaskan jawaban dalam bahasa yang dipilih saat membuat paket. Aplikasi menyimpan penjelasan pertama yang berhasil untuk setiap versi soal dan bahasa penjelasan dalam satu paket. Penjelasan itu dipakai lagi pada percobaan baru. Percobaan menyimpan salinan soal, opsi, dan kunci saat dimulai agar hasil lama tetap akurat.

## Template dan aset halaman login

Template proyek menggunakan `templates/base.html` dan dikelompokkan menurut aplikasi, misalnya `templates/accounts/`. Folder `static/` di root berisi CSS halaman di `css/pages/`, JavaScript halaman di `js/pages/`, dan font di `fonts/`. Simpan gambar antarmuka di `static/images/` saat diperlukan dan panggil aset dengan tag `{% static %}`. Folder lokal `media/` terpisah dan diabaikan oleh Git.

Setelah mengubah template login atau sumber Tailwind di `static/css/.src/pages/accounts/login.css`, buat ulang CSS dengan Node.js dan npm. Django melewati direktori tersembunyi `.src` saat menjalankan `collectstatic`.

```powershell
npm ci
npm run build:css
```

Untuk memantau perubahan saat mengedit, jalankan `npm run watch:css`. Hasil build disimpan di `static/css/pages/accounts/login.css`.

Font Atkinson Hyperlegible Next berasal dari paket Fontsource `@fontsource-variable/atkinson-hyperlegible-next@5.3.1`. Untuk memperbaruinya, gunakan `npm pack` dengan versi yang dipilih, lalu salin berkas Latin `wght-normal.woff2` dan lisensi OFL dari arsip ke `static/fonts/`. Perbarui versi di dokumentasi dan verifikasi ulang `collectstatic`.

## Penyimpanan S3 dengan Garage

Setiap nama bucket di `.env` mengaktifkan backend terkait. Jika kolomnya kosong, Django mengumpulkan aset ke `staticfiles/` dan menyimpan materi di `media/private/` seperti pada pengembangan lokal.

```dotenv
AWS_S3_REGION_NAME=garage
AWS_S3_ENDPOINT_URL=http://garage:3900
AWS_STATIC_BUCKET_NAME=question-generator-static
AWS_MEDIA_BUCKET_NAME=question-generator-materials
AWS_STATIC_CUSTOM_DOMAIN=question-generator-static.web.example.com
AWS_STATIC_URL_PROTOCOL=https:
```

Sesuaikan `AWS_S3_REGION_NAME` dengan `[s3_api].s3_region` di `garage.toml`. Isi `AWS_S3_ENDPOINT_URL` dengan alamat API yang bisa dijangkau proses Django. Django mengirim permintaan dengan path-style dan Signature V4. Pasok access key dan secret key **Garage** melalui profil atau variabel server `AWS_ACCESS_KEY_ID` dan `AWS_SECRET_ACCESS_KEY`. Beri key izin baca dan tulis pada kedua bucket. [Panduan Garage](https://garagehq.deuxfleurs.fr/documentation/quick-start/).

- **Aset web.** Aktifkan akses website untuk bucket aset saja dengan `garage bucket website --allow question-generator-static`. Gunakan hostname bucket yang dilayani `[s3_web]` sebagai `AWS_STATIC_CUSTOM_DOMAIN`, tanpa skema atau path. Arahkan hostname publik ke endpoint website melalui reverse proxy HTTPS. Izinkan origin aplikasi lewat CORS agar font bisa dimuat. Untuk tes lokal via HTTP, set `AWS_STATIC_URL_PROTOCOL=http:` dan sertakan port di hostname bila diperlukan. `collectstatic` mengunggah aset proyek dan Django admin beserta manifest dan file ber-hash ke prefix `static/`. [Panduan website Garage](https://garagehq.deuxfleurs.fr/documentation/cookbook/exposing-websites/).
- **Materi pengguna.** Biarkan akses website nonaktif pada bucket materi. PDF dan gambar tersimpan di prefix `private/`. Django membaca isinya melalui API Garage saat membuat soal, tanpa menyediakan URL file.

Untuk Amazon S3, kosongkan `AWS_S3_ENDPOINT_URL`, isi region AWS, dan gunakan kredensial AWS. `AWS_STATIC_CUSTOM_DOMAIN` dapat menunjuk ke CloudFront. Jika kosong, aset memakai URL langsung S3 dan bucket aset perlu mengizinkan akses baca publik untuk `static/*`.

Pasang dependensi terbaru proyek, bangun CSS jika sumber berubah, lalu jalankan pengumpulan aset sebelum deployment menjalankan aplikasi.

```powershell
conda run -n rag python -m pip install -r requirements.txt
conda run -n rag python manage.py collectstatic --noinput
```

Jika sudah ada unggahan lokal, hentikan perubahan materi selama penyalinan dan jalankan perintah ini dengan AWS CLI **sebelum** mengaktifkan `AWS_MEDIA_BUCKET_NAME`. Sesuaikan nama bucket, endpoint API, dan region. Jalankan AWS CLI dengan profil atau variabel kredensial Garage di shell.

```powershell
aws s3 sync .\media\private\ s3://question-generator-materials/private/ --endpoint-url http://garage:3900 --region garage
```

Pastikan semua objek sudah tersalin dan uji pembuatan soal dari materi lama setelah S3 aktif. Struktur direktori dipertahankan sehingga `storage_key` di database tetap berlaku. Perintah tersebut mempertahankan salinan lokal.

## Pemeriksaan proyek

```powershell
conda run -n rag python manage.py check
conda run -n rag python manage.py makemigrations --check --dry-run
conda run -n rag python manage.py test
```

Jalankan perintah ini dengan konfigurasi PostgreSQL pengembangan dan nama bucket S3 dikosongkan. Django membuat database terpisah untuk tes. Untuk konfigurasi produksi dan HTTPS, gunakan [panduan deploy Ansible](deploy/README.md).

## Konfigurasi OpenRouter

Setelah migrasi diterapkan, masuk dengan akun admin dan buka halaman **Pengaturan AI**. Isi satu API key OpenRouter dan dua ID model dalam format `provider/model`. Pilih model yang menerima input gambar untuk **Model vision** dan model yang mendukung keluaran JSON Schema untuk **Model pembuat soal**. Isi kedua kolom dengan ID yang sama jika satu model mendukung kedua tugas. Daftar ID dan modalitas tersedia di [katalog OpenRouter](https://openrouter.ai/models). Status **Konfigurasi tersimpan** menandakan data telah disimpan. Koneksi digunakan saat pengguna membuat paket soal.

Untuk instalasi baru, buat `AI_CREDENTIALS_ENCRYPTION_KEY` dengan perintah berikut, lalu simpan hasilnya di `.env`.

```powershell
conda run -n rag python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Simpan cadangan kunci enkripsi secara aman dan terpisah dari cadangan database. Django membutuhkannya untuk membaca API key yang sudah tersimpan. Untuk memperbarui model saja, biarkan kolom API key kosong saat mengedit. Isi kolom itu jika ingin mengganti API key.

## Skema database

```mermaid
erDiagram
    AUTH_USER ||--o{ MATERIALS_MATERIAL : memiliki
    MATERIALS_MATERIAL ||--|{ MATERIALS_MATERIALFILE : berisi
    MATERIALS_MATERIAL ||--o{ QUIZZES_QUIZ : sumber
    MATERIALS_MATERIAL ||--o{ QUIZZES_ADDITIONALQUIZSOURCE : sumber_tambahan
    QUIZZES_QUIZ ||--o{ QUIZZES_ADDITIONALQUIZSOURCE : memakai
    QUIZZES_QUIZ ||--o{ QUIZZES_QUESTION : berisi
    QUIZZES_QUESTION ||--o{ QUIZZES_ANSWERCHOICE : memiliki
    QUIZZES_QUIZ ||--o{ PRACTICE_ATTEMPT : dikerjakan
    PRACTICE_ATTEMPT ||--o{ PRACTICE_ATTEMPTQUESTION : berisi
    QUIZZES_QUIZ ||--o{ PRACTICE_QUESTIONEXPLANATION : menyimpan
```

| Tabel | Data utama |
|---|---|
| `auth_user` | Username, hash kata sandi, dan status akun dari Django. |
| `ai_providers_openroutersettings` | Satu konfigurasi aplikasi berisi API key terenkripsi, ID model vision, dan ID model pembuat soal. |
| `materials_material` | Pemilik, judul, deskripsi, dan waktu unggah materi. |
| `materials_materialfile` | File dalam satu materi beserta nama asli, kunci penyimpanan privat, tipe konten, dan ukuran. |
| `quizzes_quiz` | Judul paket soal, materi sumber utama, ID model OpenRouter, serta jenis dan versi template prompt yang dipakai. |
| `quizzes_additionalquizsource` | Relasi ke materi lain yang ikut dipakai dalam paket. |
| `quizzes_question` | Referensi paket, urutan, teks soal, dan pembahasan opsional. |
| `quizzes_answerchoice` | Referensi soal, urutan, teks pilihan, serta penanda jawaban benar. ID pilihan bisa dipakai sebagai pengenal saat menjawab. |
| `practice_attempt` | Referensi paket, jumlah soal saat percobaan dimulai, jumlah jawaban, jumlah benar, dan waktu pengiriman. Kepemilikan mengikuti paket sumber. |
| `practice_attemptquestion` | Salinan teks soal, urutan opsi, kunci jawaban, dan pilihan pengguna pada satu percobaan. |
| `practice_questionexplanation` | Penjelasan tersimpan untuk versi soal tertentu, ID model, dan versi prompt penjelasan. |

Satu materi dapat menghasilkan beberapa paket soal. Pemilik paket mengikuti pemilik materi sumber, sehingga query paket milik pengguna memakai `material__owner=request.user`. Django menolak penghapusan akun yang masih memiliki materi dan materi yang masih dipakai paket. Penghapusan paket melalui ORM turut menghapus soal dan pilihan jawabannya.

Database menjamin urutan unik dalam satu paket atau soal, dan maksimal satu pilihan benar per soal. Generator memvalidasi jumlah soal, empat pilihan berbeda, dan tepat satu jawaban benar sebelum menyimpan paket secara atomik. Paket mencatat ID model yang dipakai agar riwayat tetap dapat dibaca setelah konfigurasi OpenRouter diperbarui. Hanya halaman hasil percobaan yang sudah dikirim yang menampilkan kunci jawaban.

`storage_key` menunjuk ke berkas di penyimpanan privat. Dashboard membaca paket dan percobaan yang sudah tersimpan. Percobaan lama tanpa salinan jawaban tetap dihitung dalam ringkasan skor, sedangkan halaman review tersedia untuk percobaan dengan rincian jawaban.

Migrasi `materials.0003_material_files` memindahkan metadata file lama ke tabel lampiran. ID materi, tanggal unggah, relasi paket soal, dan file di penyimpanan tetap utuh. Jalankan migrasi saat aplikasi tidak menerima unggahan. Rollback hanya didukung jika semua materi masih memiliki tepat satu file, karena skema lama hanya dapat menyimpan satu file per materi.

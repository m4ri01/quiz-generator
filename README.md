# Question Generator

Proyek Django untuk membuat soal dari materi PDF atau gambar yang diunggah pengguna. Konfigurasi pengembangan lokal menggunakan PostgreSQL.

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

Jalankan server pengembangan.

```powershell
conda run --no-capture-output -n rag python manage.py runserver
```

Buka <http://127.0.0.1:8000/login/> dan masuk dengan username dan kata sandi akun Django. Akun pengguna biasa menuju dashboard awal di `/`. Superuser dan akun staf yang punya izin menambahkan serta mengubah konfigurasi OpenRouter menuju `/settings/ai-provider/`.

## Template dan aset halaman login

Template proyek menggunakan `templates/base.html` dan dikelompokkan menurut aplikasi, misalnya `templates/accounts/`. Folder `static/` di root berisi CSS halaman di `css/pages/`, JavaScript halaman di `js/pages/`, dan font di `fonts/`. Simpan gambar antarmuka di `static/images/` saat diperlukan dan panggil aset dengan tag `{% static %}`. Folder lokal `media/` terpisah dan diabaikan oleh Git. PDF dan gambar pengguna direncanakan disimpan secara privat.

Setelah mengubah template login atau sumber Tailwind di `static/css/.src/pages/accounts/login.css`, buat ulang CSS dengan Node.js dan npm. Django melewati direktori tersembunyi `.src` saat menjalankan `collectstatic`.

```powershell
npm ci
npm run build:css
```

Untuk memantau perubahan saat mengedit, jalankan `npm run watch:css`. Hasil build disimpan di `static/css/pages/accounts/login.css`.

Font Atkinson Hyperlegible Next berasal dari paket Fontsource `@fontsource-variable/atkinson-hyperlegible-next@5.3.1`. Untuk memperbaruinya, gunakan `npm pack` dengan versi yang dipilih, lalu salin berkas Latin `wght-normal.woff2` dan lisensi OFL dari arsip ke `static/fonts/`. Perbarui versi di dokumentasi dan verifikasi ulang `collectstatic`.

Untuk mengumpulkan aset secara lokal, jalankan `conda run -n rag python manage.py collectstatic --noinput`. Django membuat folder `staticfiles/` di root proyek, sejajar dengan `accounts/` dan `config/`. Folder hasil pengumpulan ini diabaikan oleh Git. Saat deployment ke S3 disiapkan, tujuan pengumpulan aset mengikuti backend penyimpanan `staticfiles` yang dikonfigurasi untuk deployment tersebut.

## Pemeriksaan proyek

```powershell
conda run -n rag python manage.py check
conda run -n rag python manage.py makemigrations --check --dry-run
conda run -n rag python manage.py test
```

Jalankan perintah ini dengan konfigurasi PostgreSQL pengembangan. Django membuat database terpisah untuk tes. `config.settings` digunakan untuk pengembangan lokal. Konfigurasi produksi, HTTPS, dan backend S3 masih perlu disiapkan sebelum deployment.

## Konfigurasi OpenRouter

Setelah migrasi diterapkan, masuk dengan akun admin dan buka halaman **Pengaturan AI**. Isi satu API key OpenRouter dan dua ID model dalam format `provider/model`. Pilih model yang menerima input gambar untuk **Model vision** dan model yang menghasilkan soal dari teks untuk **Model pembuat soal**. Isi kedua kolom dengan ID yang sama jika satu model mendukung kedua tugas. Daftar ID dan modalitas tersedia di [katalog OpenRouter](https://openrouter.ai/models). Status **Konfigurasi tersimpan** menandakan data telah disimpan. Koneksi ke OpenRouter akan digunakan oleh alur pembuatan soal saat diimplementasikan.

Untuk instalasi baru, buat `AI_CREDENTIALS_ENCRYPTION_KEY` dengan perintah berikut, lalu simpan hasilnya di `.env`.

```powershell
conda run -n rag python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Simpan cadangan kunci enkripsi secara aman dan terpisah dari cadangan database. Django membutuhkannya untuk membaca API key yang sudah tersimpan. Untuk memperbarui model saja, biarkan kolom API key kosong saat mengedit. Isi kolom itu jika ingin mengganti API key.

## Skema database

```mermaid
erDiagram
    AUTH_USER ||--o{ MATERIALS_MATERIAL : memiliki
    MATERIALS_MATERIAL ||--o{ QUIZZES_QUIZ : sumber
    QUIZZES_QUIZ ||--o{ QUIZZES_QUESTION : berisi
    QUIZZES_QUESTION ||--o{ QUIZZES_ANSWERCHOICE : memiliki
```

| Tabel | Data utama |
|---|---|
| `auth_user` | Username, hash kata sandi, dan status akun dari Django. |
| `ai_providers_openroutersettings` | Satu konfigurasi aplikasi berisi API key terenkripsi, ID model vision, dan ID model pembuat soal. |
| `materials_material` | Pemilik, nama file asli, kunci penyimpanan privat, tipe konten, dan ukuran. Tipe yang dicatat mencakup PDF, JPEG, PNG, dan WebP. |
| `quizzes_quiz` | Judul paket soal, satu materi sumber, dan salinan ID model OpenRouter yang dipakai. Model vision boleh kosong jika proses memakai teks saja. |
| `quizzes_question` | Referensi paket, urutan, teks soal, dan pembahasan opsional. |
| `quizzes_answerchoice` | Referensi soal, urutan, teks pilihan, serta penanda jawaban benar. ID pilihan bisa dipakai sebagai pengenal saat menjawab. |

Satu materi dapat menghasilkan beberapa paket soal. Pemilik paket mengikuti pemilik materi sumber, sehingga query paket milik pengguna memakai `material__owner=request.user`. Django menolak penghapusan akun yang masih memiliki materi dan materi yang masih dipakai paket. Penghapusan paket melalui ORM turut menghapus soal dan pilihan jawabannya.

Database menjamin urutan unik dalam satu paket atau soal, dan maksimal satu pilihan benar per soal. Saat integrasi AI dibuat, validasi jumlah soal, minimal dua pilihan per soal, dan tepat satu jawaban benar sebelum menyimpan satu paket secara atomik. Simpan ID model yang dipakai agar riwayat paket tetap dapat dibaca setelah konfigurasi OpenRouter diperbarui. Halaman latihan hanya boleh mengirim pilihan jawabannya sebelum pengguna mengirim jawaban.

`storage_key` menunjuk ke berkas di penyimpanan privat. Alur unggah perlu membuat kunci penyimpanan, memeriksa ukuran dan isi berkas, dan mencatat metadata yang sudah divalidasi. Implementasi saat ini menyediakan halaman login dan skema penyimpanan. Alur unggah, panggilan AI, dan halaman latihan masih perlu diimplementasikan.

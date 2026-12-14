# Question Generator

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Django Templates dan CSS untuk antarmuka. Untuk deployment, CSS direncanakan disajikan dari Amazon S3 sebagai aset statis Django.

## Pengguna

- Pengguna masuk untuk mengunggah materi, membuat paket soal pilihan ganda, berlatih, dan melihat riwayat skor pribadi.
- Admin mengatur satu konfigurasi OpenRouter untuk seluruh aplikasi. Konfigurasi mencakup API key, model vision, dan model pembuat soal.

## Alur utama

1. Pengguna masuk dengan akun Django.
2. Setelah OpenRouter siap, pengguna mengunggah PDF atau gambar sebagai materi.
3. Pengguna membuat paket soal dari satu materi. Paket yang berhasil dibuat disimpan di database dan bisa dikerjakan kembali dari daftar paket.
4. Pengguna mengerjakan paket dan mengirim seluruh jawaban sekaligus.
5. Pengguna melihat skor, meninjau soal yang salah beserta jawabannya dan pembahasan, lalu dapat membuka kembali hasil dari riwayat skor pribadi.

## Ketentuan produk

- Satu materi dapat menjadi sumber untuk beberapa paket soal. Paket mengikuti kepemilikan materi sumber.
- Kunci jawaban, pembahasan, dan skor tampil setelah pengguna mengirim paket.
- Pengguna hanya dapat melihat materi, paket, dan hasil latihan miliknya.
- Proyek menyediakan login dengan tujuan berbeda menurut izin akun, halaman pengaturan OpenRouter untuk admin, dashboard awal pengguna, dan model data materi serta paket soal. Unggah, pembuatan paket dengan AI, dan latihan merupakan alur yang direncanakan.

## Arah tampilan

Antarmuka web sederhana dan elegan dengan warna maroon dan navy yang lembut.

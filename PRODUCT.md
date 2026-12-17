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
2. Pengguna menggabungkan satu atau beberapa PDF dan gambar dalam satu materi. OpenRouter diperlukan pada langkah pembuatan paket.
3. Pengguna membuat paket soal dari satu materi. Paket yang berhasil dibuat disimpan di database dan bisa dikerjakan kembali dari daftar paket.
4. Pengguna mengerjakan paket dan mengirim seluruh jawaban sekaligus.
5. Pengguna melihat skor dan status tiap jawaban setelah mengirim paket. Dari halaman hasil, pengguna dapat meminta penjelasan AI per soal. Penjelasan yang sudah tersimpan bisa dibuka kembali.

## Ketentuan produk

- Satu materi dapat menjadi sumber untuk beberapa paket soal. Paket mengikuti kepemilikan materi sumber.
- Kunci jawaban, pembahasan, dan skor tampil setelah pengguna mengirim paket.
- Pengguna hanya dapat melihat materi, paket, dan hasil latihan miliknya.
- Proyek menyediakan login dengan tujuan berbeda menurut izin akun, pengaturan OpenRouter untuk admin, dashboard pengguna, unggah materi, pembuatan paket pilihan ganda lewat Haystack, pengerjaan soal, dan review dengan penjelasan AI. Halaman riwayat skor pribadi masih direncanakan.

## Arah tampilan

Antarmuka web sederhana dan elegan dengan warna maroon dan navy yang lembut.

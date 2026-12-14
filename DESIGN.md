---
name: Question Generator
description: Antarmuka masuk sederhana dengan navy lembut, maroon, dan permukaan putih hangat.
colors:
  ink: "#27344f"
  maroon: "#733e53"
  paper: "#f8f6f7"
  muted: "#545c6d"
  outline: "#7b8597"
  rose: "#f3e6eb"
  white: "#ffffff"
  maroon-hover: "#5e3043"
  maroon-active: "#4d293a"
  error-text: "#692b44"
typography:
  headline:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, sans-serif"
    fontSize: "2.75rem"
    fontWeight: 700
    lineHeight: 1.06
    letterSpacing: "-.035em"
  caption:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, sans-serif"
    fontSize: "2.75rem"
    fontWeight: 650
    lineHeight: 1.06
    letterSpacing: "-.035em"
  body:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, sans-serif"
    fontSize: "1rem"
    lineHeight: 1.55
  label:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, sans-serif"
    fontSize: ".9375rem"
    fontWeight: 650
  password-toggle:
    fontFamily: "Atkinson Hyperlegible Next, Segoe UI, sans-serif"
    fontSize: ".875rem"
    fontWeight: 650
rounded:
  control: ".5rem"
  small: ".375rem"
  sheet: ".75rem"
spacing:
  intro-gap: ".75rem"
  form-offset: "2.25rem"
  form-gap: "1.25rem"
components:
  login-submit:
    backgroundColor: "{colors.maroon}"
    textColor: "{colors.white}"
    rounded: "{rounded.control}"
    padding: ".65rem 1rem"
  login-submit-hover:
    backgroundColor: "{colors.maroon-hover}"
  login-submit-active:
    backgroundColor: "{colors.maroon-active}"
  login-field:
    backgroundColor: "{colors.white}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: ".65rem .875rem"
    width: "100%"
  password-toggle:
    textColor: "{colors.maroon}"
    typography: "{typography.password-toggle}"
    rounded: "{rounded.small}"
    padding: "0 .625rem"
  password-toggle-hover:
    backgroundColor: "{colors.rose}"
  login-error:
    backgroundColor: "{colors.rose}"
    textColor: "{colors.error-text}"
    rounded: "{rounded.control}"
    padding: ".75rem .875rem"
  field-error:
    textColor: "{colors.error-text}"
  brand-mark:
    rounded: "{rounded.small}"
    size: "1.625rem"
  practice-sheet:
    rounded: "{rounded.sheet}"
---

# Design System: Question Generator

## Overview

**Creative North Star** — Lembar latihan

Tampilan masuk terasa sederhana dan elegan. Navy lembut memberi ruang untuk identitas, permukaan putih hangat membingkai formulir, dan maroon menandai tindakan serta pilihan aktif.

Ilustrasi lembar latihan menggambarkan fungsi produk lewat tiga baris pilihan. Panduan ini mencatat pola yang digunakan pada halaman `/login/`.

**Key Characteristics**

- Panel navy lembut dan bidang formulir putih hangat.
- Maroon pada tombol utama, kontrol kata sandi, dan penanda fokus.
- Formulir satu kolom dengan label di atas kolom isian.

## Colors

### Primary

- **Maroon lembut** (`maroon`) mengisi tombol utama, mewarnai kontrol kata sandi, dan menandai fokus serta pilihan aktif. Tombol menjadi lebih gelap saat disorot atau ditekan (`maroon-hover` dan `maroon-active`).
- **Merah muda pucat** (`rose`) mengisi pesan kesalahan, pilihan pada ilustrasi, dan latar kontrol kata sandi saat disorot. Pesan kesalahan memakai teks `error-text`.

### Neutral

- **Navy lembut** (`ink`) mengisi panel identitas dan menjadi warna teks utama. **Abu kebiruan** (`muted`) dipakai pada teks pengantar.
- **Putih hangat** (`paper`) menjadi latar halaman. Kolom isian memakai putih (`white`) dengan garis tepi abu kebiruan (`outline`).

## Typography

Atkinson Hyperlegible Next digunakan untuk seluruh halaman, dengan Segoe UI dan sans-serif sebagai cadangan.

- **Judul masuk dan keterangan ilustrasi** menggunakan ukuran 2.75rem, tinggi baris 1.06, dan jarak huruf −.035em. Judul berbobot 700 dan keterangan berbobot 650.
- **Pengantar** berukuran 1rem, tinggi baris 1.55, dan lebar maksimal 35ch.
- **Label kolom isian** berukuran .9375rem dengan bobot 650. **Kontrol kata sandi** memakai bobot yang sama pada ukuran .875rem.

## Layout

Mulai 64rem, layar dibagi menjadi dua kolom berasio .92fr dan 1.08fr. Di bawahnya, identitas tampil sebagai bilah navy di atas formulir dan ilustrasi disembunyikan. Formulir berada di tengah bidangnya dengan lebar maksimal 26rem, jarak pengantar ke formulir 2.25rem, dan sela antarelemen formulir 1.25rem.

## Elevation & Depth

Formulir dan kolom isian rata dengan bidangnya. Dua lembar miring memberi kedalaman pada ilustrasi, dengan bayangan `0 12px 30px rgb(17 25 43 / 28%)` pada lembar depan.

## Shapes

Kolom isian, tombol Masuk, dan kotak pesan umum memiliki radius .5rem. Kontrol kata sandi dan tanda merek memakai radius .375rem. Ilustrasi memakai radius .75rem pada kedua lembar.

## Components

- **Tombol Masuk.** Tombol maroon dengan teks putih mengikuti lebar formulir dan memiliki tinggi minimal 3.125rem. Warna latar menjadi lebih gelap saat disorot dan ditekan.
- **Kolom isian.** Label tetap terlihat di atas kolom putih dengan tinggi minimal 3.125rem dan garis tepi 1px. Fokus keyboard memakai garis luar maroon 2px dengan jarak 3px. Kolom yang ditandai tidak valid memakai garis tepi maroon.
- **Kontrol kata sandi.** Tombol teks di ujung kolom memiliki tinggi minimal 2.75rem. Saat tersedia, tombol berganti antara “Tampilkan” dan “Sembunyikan” serta memberi ruang bagi teks kata sandi.
- **Pesan kesalahan.** Pesan umum muncul dalam kotak merah muda di atas kolom isian. Pesan per kolom muncul tepat di bawah kolom yang bersangkutan.
- **Identitas dan ilustrasi.** Tanda centang berbingkai mengawali nama produk. Ilustrasi CSS memuat dua lembar miring dengan satu pilihan maroon dan disembunyikan dari pembaca layar.

## Do's and Don'ts

### Do:

- **Do** Gunakan maroon untuk tindakan utama dan pertahankan garis fokus keyboard 2px.
- **Do** Letakkan label di atas kolom isian dan pesan kesalahan di dekat sumbernya.

### Don't:

- **Don't** Tempatkan ilustrasi lembar latihan di atas formulir pada layar di bawah 64rem.

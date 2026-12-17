# Deploy ke Ubuntu dengan Ansible

Playbook menyiapkan PostgreSQL, role dan database aplikasi, Nginx, sertifikat Let's Encrypt, serta Supervisor yang menjalankan Gunicorn sebagai user sistem terpisah. Nginx memakai virtual host Django sendiri. Untuk penyimpanan Garage yang sudah aktif, isi konfigurasi bucket dan domain aset di `.env`.

## Siapkan controller dan VPS

- Jalankan Ansible dari Linux, macOS, atau WSL. Gunakan Python 3.12 atau lebih baru di controller. Siapkan Python dengan dukungan `venv`, misalnya paket `python3-venv` di Ubuntu. Di WSL, simpan checkout dan SSH private key di filesystem Linux agar izin `0600` berlaku. [Panduan instalasi Ansible](https://docs.ansible.com/projects/ansible/latest/intro_installation.html).
- Gunakan Ubuntu 24.04 LTS atau lebih baru di VPS. Akun SSH sudah punya akses sudo dan VPS punya Python 3. Gunakan hostname khusus Django, misalnya `quiz.gulo.ink`, yang belum digunakan virtual host lain.
- Arahkan DNS hostname Django ke VPS sebelum deploy. Buka TCP 80 dan 443 agar Certbot bisa memvalidasi domain dan browser bisa memakai HTTPS. Nginx mengakses Gunicorn melalui Unix socket `/run/question-generator/django.lock`. Ansible menyiapkan direktori socket dan systemd membuatnya kembali saat boot.

Dari root repo di controller:

```bash
python3 -m venv .venv/ansible
source .venv/ansible/bin/activate
python -m pip install -r deploy/requirements-controller.txt
ansible-galaxy collection install -r deploy/requirements.yml
cp deploy/inventory.example.yml deploy/inventory.yml
cp deploy/.env.example deploy/.env
chmod 600 deploy/.env
```

Isi `deploy/inventory.yml` dengan IP atau hostname SSH, akun SSH, lokasi private key, domain Django, dan email Let's Encrypt. Isi `deploy/.env` dengan nilai produksi. File itu adalah sumber konfigurasi tunggal untuk deploy. Ansible membacanya dengan parser yang sama seperti Django, memakai kredensial database dari situ untuk provisioning, lalu menyalin file yang sama menjadi `.env` pada release. `.env` di root repo tetap bisa dipakai untuk pengembangan lokal. Kalau konfigurasi Garage sebelumnya sudah ada di `.env` lokal, salin nilai Garage yang diperlukan ke `deploy/.env`. Gunakan key Garage dengan izin baca/tulis pada bucket terkait.

Buat secret Django dengan `python -c 'import secrets; print(secrets.token_urlsafe(64))'`. Untuk instalasi baru, ulangi perintah itu untuk password PostgreSQL, lalu buat kunci Fernet dengan `python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'`. Jika memindahkan database, pertahankan `AI_CREDENTIALS_ENCRYPTION_KEY` lama agar konfigurasi AI yang sudah terenkripsi bisa dibaca. Isi tiga variabel `DJANGO_SUPERUSER_*` jika ingin membuat admin pertama. Playbook tidak mengubah password admin yang sudah ada.

## Simpan password sudo dan deploy

Simpan password sudo akun SSH sebagai `ansible_become_password` dalam file Vault. Jalankan `ansible-vault create deploy/sudo.vault.yml`, lalu isi file di editor. Password yang diminta saat membuka Vault adalah password enkripsi Vault. [Dokumentasi sudo Ansible](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html).

```yaml
ansible_become_password: "ganti-dengan-password-sudo"
```

```bash
ansible-playbook -i deploy/inventory.yml deploy/site.yml \
  --extra-vars @deploy/sudo.vault.yml --ask-vault-pass
```

Jika ingin mengetik password sudo langsung, jalankan perintah yang sama dengan `--ask-become-pass` sebagai pengganti opsi Vault. Untuk SSH key ber-passphrase, muat key melalui `ssh-agent` sebelum menjalankan Ansible.

Playbook mengunggah sumber aplikasi yang sudah di-commit di `HEAD`. Commit perubahan kode dan aset hasil build sebelum deploy. Buka `https://<domain-django>/login/` setelah pemeriksaan kesehatan lulus. Konfigurasi OpenRouter tetap dilakukan lewat halaman pengaturan admin. Biarkan `DJANGO_HSTS_SECONDS=0` saat instalasi. Setelah akses HTTPS tervalidasi, isi durasi HSTS yang diinginkan dan jalankan ulang playbook.

## Update aplikasi

Jalankan playbook yang sama setelah checkout atau pull commit baru dan setelah mengubah `deploy/.env` atau inventory. Virtualenv dibuat ulang hanya bila versi Python, Gunicorn, atau dependensi berubah. Playbook menjalankan migrasi yang masih tertunda saat menyiapkan release. `collectstatic` dijalankan saat sumber aset, dependensi, konfigurasi settings, atau tujuan penyimpanan static berubah. Supervisor memulai ulang program Django saat konfigurasi program atau release berubah. Nginx reload jika konfigurasi virtual host berubah. Certbot timer menangani perpanjangan sertifikat.

Data PostgreSQL dan media lokal bertahan antar-release. Cadangkan database dan media sebelum update dengan migrasi. Migrasi berjalan sebelum program baru aktif, jadi jadwalkan waktu pemeliharaan untuk migrasi yang tidak kompatibel dengan versi sebelumnya atau rotasi password database. Jangan jalankan dua deploy ke VPS yang sama secara paralel. Untuk memeriksa layanan, gunakan `sudo supervisorctl status question-generator` dan `sudo tail -n 100 /var/log/supervisor/question-generator.log`.

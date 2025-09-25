# To‑Do List (Login & Register) — Flask + SQLite

Aplikasi web sederhana dengan **Login, Register, Logout** dan **To‑Do List** (Tambah, Centang/Uncentang, Hapus).
UI pakai **Tailwind CDN** dengan tone warna kekinian (gradasi ungu/indigo).

## Fitur
- Register, Login, Logout
- Tambah to‑do
- Centang/Selesai (toggle)
- Hapus to‑do
- Filter: Semua / Aktif / Selesai
- Pencarian sederhana (berdasarkan judul)
- Dark mode toggle (CSS preferensi OS)

## Cara Jalankan (Windows / macOS / Linux)
1. Pastikan sudah ada **Python 3.10+**.
2. **Windows**: klik dua kali `run_windows.bat` (atau jalankan dari Command Prompt).
   - Script ini otomatis membuat virtualenv, install dependency, lalu menjalankan server.
3. **macOS/Linux**:
   ```bash
   bash run_unix.sh
   ```
4. Buka browser ke: http://127.0.0.1:5000

## Login Demo
- Anda bisa **Register** user baru langsung di halaman Register.

## Struktur
```
app.py
requirements.txt
run_windows.bat
run_unix.sh
templates/
  base.html
  auth_login.html
  auth_register.html
  todos.html
static/
  app.js
```

## Catatan
- Database: `instance/app.db` dibuat otomatis saat pertama run.
- Untuk reset, hapus file `instance/app.db`.
- Aplikasi ini untuk demo/belajar (tanpa CSRF, tanpa email verifikasi). Jangan pakai di produksi apa adanya.

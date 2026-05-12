# 🧩 Slider CAPTCHA Auto-Solver (Android)

Skrip Python untuk otomatisasi penyelesaian slider CAPTCHA di Android.
Bisa dijalankan langsung di **Termux** atau dari **PC via ADB**.

---

## 📱 Quick Start di HP (Termux)

### 1. Install Termux
Download [Termux dari F-Droid](https://f-droid.org/packages/com.termux/) (jangan dari Play Store, versi lama).

### 2. Clone repo & install
```bash
pkg update && pkg upgrade -y
pkg install git python build-essential cmake libjpeg-turbo libpng -y

# Clone dari GitHub
git clone https://github.com/Radiaas/captcha-solver.git
cd captcha-solver

# Install dependencies Python (opencv headless + numpy)
pip install -r requirements.txt
```

> **Kalau pip install error**, coba install manual:
> ```bash
> pip install numpy
> pip install opencv-python-headless
> ```

### 3. Jalankan
```bash
python captcha_solver.py
```

> **Catatan:** Termux butuh izin `STORAGE` dan `DISPLAY_OVER_OTHER_APPS` untuk screenshot. Jalankan `termux-setup-storage` kalau belum.

---

## 💻 Instalasi di PC (via ADB)

```bash
# Pastikan ADB sudah terinstall dan device terhubung
adb devices

# Clone repo
git clone https://github.com/Radiaas/captcha-solver.git
cd captcha-solver

# Install dependencies
pip install -r requirements.txt

# Jalankan
python captcha_solver.py
```

---

## 🔄 Update Script di HP

Kalau ada update, tinggal pull:
```bash
cd captcha-solver
git pull
```

---

## ⚙️ Konfigurasi

Edit variabel di bagian atas `captcha_solver.py`:

| Variabel | Default | Keterangan |
|---|---|---|
| `CHECK_INTERVAL` | `2` | Interval cek layar (detik) |
| `SWIPE_DURATION_MS` | `700` | Durasi swipe (ms) |
| `SCREENSHOT_DEVICE_PATH` | `/sdcard/captcha_screen.png` | Path screenshot di HP |

---

## 🛠️ Cara Kerja

1. **Monitor layar** — Screenshot otomatis setiap 2 detik
2. **Deteksi captcha** — Analisis warna & layout untuk menemukan dialog captcha
3. **Cari lubang puzzle** — OpenCV edge detection + shadow analysis
4. **Swipe otomatis** — Kirim input swipe dari slider ke posisi lubang puzzle
5. **Verifikasi** — Cek apakah captcha hilang setelah swipe

---

## 📁 Struktur File

```
captcha-solver/
├── captcha_solver.py     # Skrip utama
├── requirements.txt      # Dependencies Python
├── .gitignore            # Git ignore rules
└── README.md             # Dokumentasi ini
```

---

## ⚠️ Disclaimer

Tool ini dibuat untuk keperluan edukasi dan otomatisasi pribadi.
Gunakan dengan bijak dan tanggung jawab sendiri.

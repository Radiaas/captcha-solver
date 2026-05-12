#!/usr/bin/env python3
"""
=============================================================
  SLIDER CAPTCHA AUTO-SOLVER untuk Android (Termux / ADB)
=============================================================
  Menangani captcha tipe "Geser slider untuk menyelesaikan
  puzzle" — jenis yang memiliki:
    - Gambar latar (foto)
    - Potongan puzzle warna-warni di sisi kiri
    - Lubang puzzle gelap/abu-abu di tengah gambar
    - Slider bar di bawah gambar

  CARA INSTALL DI TERMUX:
    pkg update && pkg upgrade -y
    pkg install python opencv -y
    pip install opencv-python numpy

  CARA INSTALL VIA PC (ADB):
    pip install opencv-python numpy

  CARA PAKAI:
    python captcha_solver.py
=============================================================
"""

import subprocess
import time
import os
import sys
import random

import cv2
import numpy as np


# ============================================================
# KONFIGURASI
# ============================================================

# Path screenshot sementara di HP
SCREENSHOT_DEVICE_PATH = "/sdcard/captcha_screen.png"
# Path screenshot lokal (untuk mode ADB dari PC)
SCREENSHOT_LOCAL_PATH = "captcha_screen.png"

# Interval pengecekan layar (detik)
CHECK_INTERVAL = 2

# Durasi swipe (milidetik) — 600-800ms supaya animasi halus
SWIPE_DURATION_MS = 700

# Deteksi otomatis: Termux atau ADB dari PC
IS_TERMUX = os.path.exists("/data/data/com.termux")

# Teks yang muncul di header captcha (untuk deteksi via OCR-like)
# Kita tidak pakai OCR, tapi deteksi warna & layout
CAPTCHA_TEXTS = ["geser", "slider", "puzzle"]


# ============================================================
# FUNGSI UTILITAS DASAR
# ============================================================

def log(pesan, level="*"):
    """Cetak pesan dengan timestamp."""
    waktu = time.strftime("%H:%M:%S")
    print(f"[{waktu}] [{level}] {pesan}")


def jalankan_cmd(cmd):
    """
    Menjalankan shell command.
    Return: (sukses: bool, output: str)
    """
    try:
        result = subprocess.run(
            cmd, shell=True,
            capture_output=True, text=True, timeout=15
        )
        return result.returncode == 0, result.stdout.strip()
    except subprocess.TimeoutExpired:
        log("Command timeout!", "!")
        return False, ""
    except Exception as e:
        log(f"Error command: {e}", "!")
        return False, ""


def ambil_screenshot():
    """
    Ambil screenshot dari layar Android.
    Otomatis pilih mode Termux atau ADB.
    Return: gambar (numpy array) atau None jika gagal.
    """
    if IS_TERMUX:
        # --- Mode Termux: langsung di HP ---
        ok, _ = jalankan_cmd(f"screencap -p {SCREENSHOT_DEVICE_PATH}")
        if ok:
            return cv2.imread(SCREENSHOT_DEVICE_PATH)
    else:
        # --- Mode ADB: dari PC ---
        ok, _ = jalankan_cmd(
            f"adb shell screencap -p {SCREENSHOT_DEVICE_PATH}"
        )
        if ok:
            ok2, _ = jalankan_cmd(
                f"adb pull {SCREENSHOT_DEVICE_PATH} {SCREENSHOT_LOCAL_PATH}"
            )
            if ok2:
                return cv2.imread(SCREENSHOT_LOCAL_PATH)

    log("Gagal ambil screenshot!", "!")
    return None


def kirim_swipe(x1, y1, x2, y2, durasi_ms=SWIPE_DURATION_MS):
    """
    Kirim perintah swipe ke layar Android.
    Tambah sedikit random agar gerakan lebih natural.
    """
    # Variasi kecil biar tidak persis sama tiap kali
    y_offset = random.randint(-2, 2)
    durasi = durasi_ms + random.randint(-50, 50)

    y1 += y_offset
    y2 += y_offset

    prefix = "" if IS_TERMUX else "adb shell "
    cmd = f"{prefix}input swipe {x1} {y1} {x2} {y2} {durasi}"

    log(f"Swipe: ({x1},{y1}) → ({x2},{y2}) | {durasi}ms", ">")
    ok, _ = jalankan_cmd(cmd)
    return ok


# ============================================================
# DETEKSI CAPTCHA DI LAYAR
# ============================================================

def deteksi_area_captcha(screenshot):
    """
    Mendeteksi apakah dialog captcha muncul di layar.

    Strategi deteksi:
    1. Cari area putih besar di tengah layar (dialog popup)
    2. Di dalam area putih, cari gambar berwarna (foto puzzle)
    3. Di bawah gambar, cari slider bar (area abu-abu/putih panjang)

    Return: dict dengan info area captcha, atau None jika tidak ada.
    """
    h, w = screenshot.shape[:2]

    # Konversi ke grayscale
    gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

    # --- Langkah 1: Cari area putih besar (dialog captcha) ---
    # Threshold untuk area putih (pixel > 230 = putih)
    _, white_mask = cv2.threshold(gray, 230, 255, cv2.THRESH_BINARY)

    # Cari kontur area putih
    contours, _ = cv2.findContours(
        white_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    # Filter: cari kontur besar yang kemungkinan dialog captcha
    dialog_rect = None
    min_dialog_area = (w * h) * 0.05  # Minimal 5% dari layar

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area > min_dialog_area:
            x, y, cw, ch = cv2.boundingRect(cnt)
            # Dialog captcha biasanya di tengah layar
            center_x = x + cw // 2
            if abs(center_x - w // 2) < w * 0.3:  # Dekat tengah
                if dialog_rect is None or area > dialog_rect[4]:
                    dialog_rect = (x, y, cw, ch, area)

    if dialog_rect is None:
        return None

    dx, dy, dw, dh = dialog_rect[:4]

    # --- Langkah 2: Cari area gambar puzzle di dalam dialog ---
    # Area gambar biasanya ada border warna/shadow
    dialog_crop = screenshot[dy:dy+dh, dx:dx+dw]
    dialog_gray = gray[dy:dy+dh, dx:dx+dw]

    # Cari area yang BUKAN putih di dalam dialog (= gambar puzzle)
    _, non_white = cv2.threshold(dialog_gray, 220, 255, cv2.THRESH_BINARY_INV)

    # Erode + dilate untuk bersihkan noise
    kernel = np.ones((5, 5), np.uint8)
    non_white = cv2.morphologyEx(non_white, cv2.MORPH_CLOSE, kernel)
    non_white = cv2.morphologyEx(non_white, cv2.MORPH_OPEN, kernel)

    img_contours, _ = cv2.findContours(
        non_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    # Cari kontur terbesar = area gambar puzzle
    gambar_rect = None
    for cnt in img_contours:
        area = cv2.contourArea(cnt)
        if area > (dw * dh) * 0.15:  # Minimal 15% dari dialog
            x, y, cw, ch = cv2.boundingRect(cnt)
            if gambar_rect is None or area > gambar_rect[4]:
                gambar_rect = (x, y, cw, ch, area)

    if gambar_rect is None:
        return None

    gx, gy, gw, gh = gambar_rect[:4]

    # Koordinat absolut area gambar puzzle
    abs_gx = dx + gx
    abs_gy = dy + gy

    # --- Langkah 3: Estimasi posisi slider bar ---
    # Slider bar biasanya tepat di bawah gambar puzzle
    slider_y = abs_gy + gh + int(dh * 0.05)  # Sedikit di bawah gambar
    slider_x_start = abs_gx + int(gw * 0.05)  # Kiri slider bar
    slider_x_end = abs_gx + int(gw * 0.95)    # Kanan slider bar

    return {
        "dialog": (dx, dy, dw, dh),
        "gambar": (abs_gx, abs_gy, gw, gh),
        "slider_y": slider_y,
        "slider_x_start": slider_x_start,
        "slider_x_end": slider_x_end,
    }


# ============================================================
# CARI LUBANG PUZZLE (SHADOW/HOLE)
# ============================================================

def cari_lubang_puzzle(gambar_area):
    """
    Mencari posisi lubang puzzle (shadow gelap) di dalam gambar.

    Strategi:
    1. Lubang puzzle biasanya berwarna abu-abu gelap/semi-transparan
    2. Bentuknya menyerupai puzzle piece (ada tonjolan)
    3. Posisinya biasanya di tengah atau kanan gambar

    Metode:
    - Deteksi area gelap/abu-abu yang kontras dengan latar
    - Gunakan edge detection + kontur filtering
    - Cari kontur yang mirip bentuk puzzle piece

    Return: (x_tengah, y_tengah) posisi lubang, atau (None, None)
    """
    h, w = gambar_area.shape[:2]

    # --- Metode 1: Deteksi area abu-abu gelap (shadow puzzle) ---
    # Konversi ke HSV untuk deteksi warna yang lebih baik
    hsv = cv2.cvtColor(gambar_area, cv2.COLOR_BGR2HSV)

    # Lubang puzzle biasanya: saturasi rendah, value sedang-rendah
    # (abu-abu gelap, semi-transparan)
    lower_shadow = np.array([0, 0, 40])
    upper_shadow = np.array([180, 80, 140])
    mask_shadow = cv2.inRange(hsv, lower_shadow, upper_shadow)

    # Bersihkan noise
    kernel = np.ones((5, 5), np.uint8)
    mask_shadow = cv2.morphologyEx(mask_shadow, cv2.MORPH_CLOSE, kernel)
    mask_shadow = cv2.morphologyEx(mask_shadow, cv2.MORPH_OPEN, kernel)

    # Cari kontur dari area shadow
    contours_shadow, _ = cv2.findContours(
        mask_shadow, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    # --- Metode 2: Edge detection sebagai fallback ---
    gray = cv2.cvtColor(gambar_area, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)
    edges = cv2.dilate(edges, kernel, iterations=2)

    contours_edge, _ = cv2.findContours(
        edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    # Gabungkan semua kandidat kontur
    semua_kandidat = []

    for cnt in contours_shadow + contours_edge:
        area = cv2.contourArea(cnt)
        x, y, cw, ch = cv2.boundingRect(cnt)

        # Filter ukuran: lubang puzzle biasanya 3-20% dari gambar
        min_area = (w * h) * 0.02
        max_area = (w * h) * 0.20

        if min_area < area < max_area:
            # Filter rasio aspek (puzzle piece mendekati persegi)
            rasio = float(cw) / ch if ch > 0 else 0
            if 0.4 < rasio < 2.5:
                # Hitung skor: prioritaskan yang di tengah-kanan gambar
                # (lubang biasanya bukan di pinggir kiri)
                skor_posisi = x / w  # 0.0 (kiri) sampai 1.0 (kanan)
                skor_ukuran = area / (w * h)  # Normalisasi ukuran

                # Skor gabungan: posisi tengah-kanan + ukuran wajar
                skor = skor_posisi * 0.6 + skor_ukuran * 0.4

                semua_kandidat.append({
                    "contour": cnt,
                    "x": x, "y": y, "w": cw, "h": ch,
                    "area": area, "skor": skor
                })

    if not semua_kandidat:
        return None, None

    # Urutkan berdasarkan skor (tertinggi = paling mungkin lubang puzzle)
    semua_kandidat.sort(key=lambda k: k["skor"], reverse=True)

    best = semua_kandidat[0]
    target_x = best["x"] + best["w"] // 2
    target_y = best["y"] + best["h"] // 2

    log(f"Lubang puzzle ditemukan: ({target_x},{target_y}) "
        f"| Size: {best['w']}x{best['h']} | Skor: {best['skor']:.3f}", "+")

    return target_x, target_y


def cari_puzzle_piece(gambar_area):
    """
    Mencari posisi puzzle piece (potongan warna-warni) di sisi kiri.
    Puzzle piece biasanya berwarna mencolok dan ada di kiri gambar.

    Return: (x_tengah, y_tengah) atau (None, None)
    """
    h, w = gambar_area.shape[:2]

    # Fokus ke 40% kiri gambar (puzzle piece selalu di kiri)
    area_kiri = gambar_area[:, :int(w * 0.4)]

    # Konversi ke HSV
    hsv = cv2.cvtColor(area_kiri, cv2.COLOR_BGR2HSV)

    # Puzzle piece biasanya punya saturasi tinggi (berwarna mencolok)
    # dan berbeda dari latar belakang
    lower_color = np.array([0, 60, 60])
    upper_color = np.array([180, 255, 255])
    mask = cv2.inRange(hsv, lower_color, upper_color)

    # Edge detection untuk deteksi bentuk puzzle piece
    gray = cv2.cvtColor(area_kiri, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    edges = cv2.Canny(blur, 30, 100)

    kernel = np.ones((3, 3), np.uint8)
    edges = cv2.dilate(edges, kernel, iterations=2)

    contours, _ = cv2.findContours(
        edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    for cnt in contours:
        area = cv2.contourArea(cnt)
        x, y, cw, ch = cv2.boundingRect(cnt)

        # Puzzle piece ukurannya mirip lubang puzzle
        min_area = (w * h) * 0.01
        max_area = (w * h) * 0.15

        if min_area < area < max_area:
            rasio = float(cw) / ch if ch > 0 else 0
            if 0.4 < rasio < 2.5:
                center_x = x + cw // 2
                center_y = y + ch // 2
                log(f"Puzzle piece ditemukan di kiri: ({center_x},{center_y})", "+")
                return center_x, center_y

    return None, None


# ============================================================
# DETEKSI CAPTCHA DENGAN METODE WARNA BACKGROUND
# ============================================================

def deteksi_captcha_simple(screenshot):
    """
    Metode deteksi captcha yang lebih sederhana dan robust:
    - Cari area dengan background gelap/semi-transparan (overlay)
    - Di tengahnya ada popup putih besar
    - Popup berisi gambar dan slider

    Return: True jika captcha terdeteksi, False jika tidak
    """
    h, w = screenshot.shape[:2]
    gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

    # Cek apakah ada area overlay gelap (tanda popup/dialog)
    # Hitung persentase pixel gelap di layar
    dark_pixels = np.sum(gray < 60)
    total_pixels = h * w
    dark_ratio = dark_pixels / total_pixels

    # Jika 15-70% layar gelap, kemungkinan ada overlay dialog
    if not (0.10 < dark_ratio < 0.75):
        return False

    # Cek apakah ada area putih besar di tengah (popup dialog)
    # Crop area tengah layar
    center_crop = gray[
        int(h * 0.15):int(h * 0.85),
        int(w * 0.1):int(w * 0.9)
    ]
    white_pixels = np.sum(center_crop > 230)
    center_total = center_crop.shape[0] * center_crop.shape[1]
    white_ratio = white_pixels / center_total

    # Jika > 15% area tengah putih, ada popup
    if white_ratio > 0.15:
        return True

    return False


# ============================================================
# FUNGSI UTAMA: SOLVE CAPTCHA
# ============================================================

def solve_captcha(screenshot):
    """
    Proses lengkap menyelesaikan captcha:
    1. Deteksi area captcha (dialog, gambar, slider)
    2. Cari lubang puzzle di gambar
    3. Hitung posisi slider awal dan jarak geser
    4. Kirim swipe

    Return: True jika berhasil kirim swipe
    """
    h_screen, w_screen = screenshot.shape[:2]

    # --- Langkah 1: Deteksi area captcha ---
    info = deteksi_area_captcha(screenshot)

    if info is None:
        log("Gagal mendeteksi area captcha secara detail", "!")

        # Fallback: estimasi area captcha dari screenshot
        # Biasanya captcha ada di tengah layar
        gx = int(w_screen * 0.05)
        gy = int(h_screen * 0.15)
        gw = int(w_screen * 0.90)
        gh = int(h_screen * 0.45)

        info = {
            "gambar": (gx, gy, gw, gh),
            "slider_y": int(h_screen * 0.65),
            "slider_x_start": int(w_screen * 0.08),
            "slider_x_end": int(w_screen * 0.92),
        }
        log(f"Menggunakan estimasi area: gambar=({gx},{gy},{gw},{gh})", "*")

    gx, gy, gw, gh = info["gambar"]
    slider_y = info["slider_y"]
    slider_x_start = info["slider_x_start"]

    # --- Langkah 2: Crop area gambar puzzle ---
    gambar_crop = screenshot[gy:gy+gh, gx:gx+gw]

    if gambar_crop.size == 0:
        log("Area gambar kosong!", "!")
        return False

    # --- Langkah 3: Cari lubang puzzle ---
    target_x, target_y = cari_lubang_puzzle(gambar_crop)

    if target_x is None:
        log("Lubang puzzle tidak ditemukan, coba metode alternatif...", "!")

        # Metode alternatif: template matching dengan shadow
        # Cari area paling gelap yang berbentuk kotak di gambar
        gray_crop = cv2.cvtColor(gambar_crop, cv2.COLOR_BGR2GRAY)

        # Bagi gambar jadi grid dan cari area paling gelap
        grid_size = 20
        min_brightness = 255
        min_gx, min_gy = 0, 0

        for gy_grid in range(0, gambar_crop.shape[0] - grid_size, grid_size // 2):
            for gx_grid in range(int(gambar_crop.shape[1] * 0.2),
                                  gambar_crop.shape[1] - grid_size,
                                  grid_size // 2):
                patch = gray_crop[gy_grid:gy_grid+grid_size,
                                  gx_grid:gx_grid+grid_size]
                avg = np.mean(patch)
                if avg < min_brightness:
                    min_brightness = avg
                    min_gx = gx_grid + grid_size // 2
                    min_gy = gy_grid + grid_size // 2

        if min_brightness < 120:  # Area cukup gelap
            target_x = min_gx
            target_y = min_gy
            log(f"Alternatif: area gelap di ({target_x},{target_y}) "
                f"| brightness={min_brightness:.0f}", "+")
        else:
            log("Semua metode gagal menemukan lubang puzzle!", "!")
            return False

    # --- Langkah 4: Hitung koordinat swipe absolut ---
    # Posisi awal: slider button (kiri bawah)
    swipe_start_x = slider_x_start
    swipe_start_y = slider_y

    # Posisi tujuan: sejauh lubang puzzle dari kiri gambar
    # Target_x adalah posisi relatif di dalam gambar crop
    # Perlu dikonversi ke posisi absolut di layar
    swipe_end_x = gx + target_x
    swipe_end_y = slider_y  # Y tetap sama (geser horizontal)

    jarak = swipe_end_x - swipe_start_x
    log(f"Jarak geser: {jarak} pixel", "*")
    log(f"Dari ({swipe_start_x},{swipe_start_y}) "
        f"ke ({swipe_end_x},{swipe_end_y})", "*")

    if jarak < 20:
        log("Jarak terlalu pendek, kemungkinan salah deteksi!", "!")
        return False

    if jarak > w_screen * 0.9:
        log("Jarak terlalu jauh, kemungkinan salah deteksi!", "!")
        return False

    # --- Langkah 5: Kirim swipe ---
    log("Mengirim swipe...", ">")
    berhasil = kirim_swipe(
        swipe_start_x, swipe_start_y,
        swipe_end_x, swipe_end_y
    )

    return berhasil


# ============================================================
# FUNGSI LOOP UTAMA
# ============================================================

def main():
    """
    Loop utama skrip:
    - Ambil screenshot setiap 2 detik
    - Cek apakah captcha muncul
    - Jika ya, otomatis solve
    """
    print("=" * 55)
    print("  🧩 SLIDER CAPTCHA AUTO-SOLVER")
    print(f"  Mode  : {'TERMUX (langsung di HP)' if IS_TERMUX else 'ADB (dari PC)'}")
    print(f"  Check : Setiap {CHECK_INTERVAL} detik")
    print(f"  Swipe : {SWIPE_DURATION_MS}ms (±50ms)")
    print("=" * 55)

    # Cek koneksi ADB (jika dari PC)
    if not IS_TERMUX:
        ok, output = jalankan_cmd("adb devices")
        if not ok:
            log("ADB tidak ditemukan! Install dulu.", "!")
            sys.exit(1)
        if output.count("\n") < 1 or "device" not in output.split("\n")[-1]:
            log("Tidak ada device terhubung!", "!")
            log("Pastikan: USB debugging aktif & 'adb devices' menampilkan device", "!")
            sys.exit(1)
        log("ADB terhubung ✓", "+")

    print()
    log("Mulai memantau layar... (Ctrl+C untuk berhenti)")
    print()

    counter = 0
    consecutive_fails = 0

    while True:
        try:
            counter += 1

            # --- Ambil screenshot ---
            screenshot = ambil_screenshot()
            if screenshot is None:
                time.sleep(CHECK_INTERVAL)
                continue

            # --- Cek apakah captcha muncul ---
            if not deteksi_captcha_simple(screenshot):
                # Tidak ada captcha, tunggu dan lanjut
                if counter % 5 == 1:  # Print tiap 5 loop biar tidak spam
                    log(f"[#{counter}] Menunggu captcha...")
                time.sleep(CHECK_INTERVAL)
                consecutive_fails = 0
                continue

            # --- Captcha terdeteksi! ---
            print()
            log(f"[#{counter}] ★ CAPTCHA TERDETEKSI!", "+")
            print("-" * 45)

            berhasil = solve_captcha(screenshot)

            if berhasil:
                log("Swipe terkirim! Menunggu verifikasi...", "✓")
                consecutive_fails = 0
                # Tunggu animasi captcha
                time.sleep(2)

                # Cek ulang apakah captcha masih ada
                screenshot2 = ambil_screenshot()
                if screenshot2 is not None:
                    if not deteksi_captcha_simple(screenshot2):
                        log("Captcha HILANG — kemungkinan BERHASIL! 🎉", "✓")
                    else:
                        log("Captcha masih ada, akan coba lagi...", "!")
                        consecutive_fails += 1
            else:
                log("Gagal solve captcha", "✗")
                consecutive_fails += 1

            print("-" * 45)
            print()

            # Jika gagal terus, tunggu lebih lama
            if consecutive_fails >= 3:
                log(f"Gagal {consecutive_fails}x berturut-turut, "
                    f"tunggu 5 detik...", "!")
                time.sleep(5)
                consecutive_fails = 0
            else:
                time.sleep(CHECK_INTERVAL * 1.5)

        except KeyboardInterrupt:
            print()
            log("Dihentikan oleh user. Bye! 👋")
            break
        except Exception as e:
            log(f"Error: {e}", "!")
            time.sleep(CHECK_INTERVAL)


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    main()

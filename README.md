# Toolkit Pengolahan Peta WS/WSS - BPS Kabupaten Sidenreng Rappang (7314)

Kumpulan 3 skrip Python untuk mengolah hasil scan peta Wilayah Survei (WS), Sub WS, WSS, dan Sub WSS pada kegiatan Sensus Ekonomi:

| Skrip | Fungsi singkat |
|---|---|
| `rename_peta.py` | Membaca judul & ID peta lewat OCR, merotasi gambar agar tegak, lalu mengganti nama dan memindahkannya ke folder kecamatan. |
| `rename_manual.py` | Memproses ulang peta yang **gagal** dibaca OCR, berdasarkan Excel yang nama barunya diisi manual. |
| `copy_jgw.py` | Menyalin file world file `.jgw` ke subfolder peta yang punya nama file sama. |

---

## Daftar Isi

1. [Alur Kerja](#alur-kerja)
2. [Persyaratan & Dependensi](#persyaratan--dependensi)
3. [Instalasi](#instalasi)
4. [Struktur Folder](#struktur-folder)
5. [Skrip 1: rename_peta.py](#1-rename_petapy)
6. [Skrip 2: rename_manual.py](#2-rename_manualpy)
7. [Skrip 3: copy_jgw.py](#3-copy_jgwpy)
8. [Format Penamaan File](#format-penamaan-file)
9. [Kode Kecamatan](#kode-kecamatan)
10. [Pemecahan Masalah](#pemecahan-masalah)
11. [Catatan Penting](#catatan-penting)

---

## Alur Kerja

```
Scan peta (campur aduk, nama acak, orientasi miring)
        │
        ▼
 ┌──────────────────┐   berhasil    ┌──────────────────────────────┐
 │  rename_peta.py  │ ────────────► │ Folder "073 WATANG PULU" dst │
 └──────────────────┘               │ (nama baru + sudah tegak)    │
        │ gagal                     └──────────────────────────────┘
        ▼                                         ▲
 Folder GAGAL + daftar_gagal_*.xlsx               │
        │  isi kolom nama_file_baru manual        │
        ▼                                         │
 ┌──────────────────┐   dipindah ke folder kec.   │
 │ rename_manual.py │ ────────────────────────────┘
 └──────────────────┘
        │
        ▼  (peta sudah rapi per kecamatan)
 ┌──────────────────┐
 │   copy_jgw.py    │  → salin .jgw yang namanya sama ke tiap subfolder peta
 └──────────────────┘
```

Urutan yang disarankan: **`rename_peta.py` → `rename_manual.py` → `copy_jgw.py`**

---

## Persyaratan & Dependensi

### Sistem
- **Python 3.8 atau lebih baru** (disarankan 3.9 - 3.11)
- Windows (path pada contoh memakai format Windows; skrip juga bisa berjalan di Linux/macOS)
- Koneksi internet saat pertama kali menjalankan `rename_peta.py` (EasyOCR mengunduh model sekali saja)
- RAM minimal 4 GB; GPU NVIDIA + CUDA bersifat opsional (mempercepat OCR)

### Dependensi per skrip

| Skrip | Library pihak ketiga | Library bawaan Python |
|---|---|---|
| `rename_peta.py` | `easyocr`, `opencv-python`, `numpy`, `openpyxl` | argparse, csv, re, shutil, sys, datetime, pathlib |
| `rename_manual.py` | `openpyxl`, **serta** `opencv-python` & `numpy` (karena mengimpor `rename_peta.py`) | argparse, csv, re, shutil, sys, datetime, pathlib |
| `copy_jgw.py` | *tidak ada* | csv, shutil, datetime, pathlib |

Catatan:
- `easyocr` otomatis memasang **PyTorch** (`torch`) sebagai dependensinya. Ukurannya besar (beberapa ratus MB).
- `rename_manual.py` memakai `from rename_peta import ...`, jadi **kedua file harus berada di folder yang sama**.

### Ringkasan paket pip

```
easyocr
opencv-python
numpy
openpyxl
```

---

## Instalasi

### 1. Pasang Python
Unduh dari <https://www.python.org/downloads/>. Saat instalasi di Windows, **centang "Add Python to PATH"**.

Cek instalasi:
```bat
python --version
pip --version
```

### 2. Siapkan folder skrip
Letakkan ketiga file dalam satu folder, misalnya `D:\Skrip\`:

```
D:\Skrip\
├── rename_peta.py
├── rename_manual.py
└── copy_jgw.py
```

### 3. (Disarankan) Buat virtual environment
```bat
cd D:\Skrip
python -m venv venv
venv\Scripts\activate
```

### 4. Pasang dependensi
```bat
pip install easyocr opencv-python numpy openpyxl
```

Atau simpan isi berikut sebagai `requirements.txt`, lalu jalankan `pip install -r requirements.txt`:
```
easyocr
opencv-python
numpy
openpyxl
```

### 5. (Opsional) Aktifkan GPU
Jika punya GPU NVIDIA, pasang PyTorch versi CUDA sesuai petunjuk di <https://pytorch.org/get-started/locally/>. Skrip akan otomatis memakai GPU bila `torch.cuda.is_available()` bernilai `True`; jika tidak, otomatis memakai CPU.

### 6. Uji instalasi
```bat
python -c "import easyocr, cv2, numpy, openpyxl; print('OK')"
```

---

## Struktur Folder

Contoh folder kerja untuk `rename_peta.py` dan `rename_manual.py` (misal `D:\Peta\Input`):

**Sebelum dijalankan**
```
D:\Peta\Input\
├── scan001.jpg
├── scan002.jpg
└── ...
```

**Sesudah dijalankan**
```
D:\Peta\Input\
├── 030 WATANG PULU\
│   ├── 73140300070001_WS.jpg
│   └── 7314030003000701_WSS.jpg
├── 040 BARANTI\
│   └── 73140400040010_WS-2.jpg
├── GAGAL\                              ← peta yang tidak terbaca OCR (sudah dirotasi bila bisa)
├── log_rename_20261213_185300.csv      ← log proses
└── daftar_gagal_20261213_185300.xlsx   ← daftar untuk diisi manual
```

Untuk `copy_jgw.py`:
```
...\01_input\
├── 01_Scan peta WSS\          ← FOLDER_PETA (berisi subfolder kecamatan)
│   ├── 030 WATANG PULU\
│   ├── 040 BARANTI\
│   └── ...
├── 02_Atlas JGW Peta\         ← FOLDER_JGW (berisi file .jgw)
│   ├── 73140300070001_WS.jgw
│   └── ...
└── log_copy_jgw_*.csv         ← dibuat otomatis
```

---

## 1. `rename_peta.py`

Mengganti nama + merotasi peta otomatis dengan OCR.

### Cara kerja
1. Mencari semua gambar (`.jpg .jpeg .png .tif .tiff .bmp`) di folder (tidak rekursif).
2. Untuk tiap gambar, mencoba 4 rotasi (0°, 90° searah jarum jam, 90° berlawanan, 180°) sampai teks **"PETA WS"** atau **"PETA WSS"** terbaca di bagian kiri atas (12% tinggi, 75% lebar).
3. Mendeteksi kata **INSET** + nomornya (untuk Sub WS / Sub WSS).
4. Membaca **ID peta** di kanan atas: 14 digit untuk WS, 16 digit untuk WSS, diawali `7314`.
5. Digit ke-5 s/d ke-7 ID menentukan kecamatan.
6. Menyimpan gambar yang sudah tegak dengan nama baru ke folder kecamatan, lalu menghapus file asal.
7. Gambar yang gagal dipindah ke folder `GAGAL` (tetap dirotasi bila orientasi berhasil dideteksi).
8. Membuat log CSV dan Excel `daftar_gagal_*.xlsx`.

### Penggunaan
```bat
:: Uji coba dulu, TIDAK mengubah/memindah file apa pun
python rename_peta.py "D:\Peta\Input" --dry-run

:: Jalankan sungguhan
python rename_peta.py "D:\Peta\Input"

:: Tanpa argumen: skrip akan menanyakan path folder
python rename_peta.py
```

| Argumen | Keterangan |
|---|---|
| `folder` | (opsional) Folder berisi file peta. Jika dikosongkan akan ditanya; jika tetap kosong, memakai folder tempat skrip berada. |
| `--dry-run` | Hanya menampilkan hasil, tanpa merotasi atau memindah file. |

### Output
- Folder kecamatan, misalnya `030 WATANG PULU\` berisi peta bernama baru.
- Folder `GAGAL\` berisi peta yang gagal.
- `log_rename_<waktu>.csv` (pemisah `;`, encoding UTF-8 BOM, bisa dibuka di Excel) dengan kolom: `file_asal, status, jenis, id, inset, kecamatan, tujuan, rotasi, judul_ocr, catatan`.
- `daftar_gagal_<waktu>.xlsx` berisi kolom `no`, `nama_file_lama`, `nama_file_baru` (kolom kuning diisi manual). Hanya dibuat jika ada yang gagal dan bukan mode dry-run.

### Penyebab umum gagal
- Judul "PETA WS/WSS" tidak terbaca di semua rotasi
- Ada kata INSET tapi nomornya tidak terbaca
- ID 14/16 digit berawalan `7314` tidak ditemukan
- Kode kecamatan dari ID tidak dikenal
- File gambar rusak / tidak bisa dibaca

### Parameter yang bisa disesuaikan (bagian KONFIGURASI di dalam file)

| Variabel | Default | Fungsi |
|---|---|---|
| `KODE_KAB` | `"7314"` | Awalan ID peta |
| `KECAMATAN` | 11 kecamatan | Kode → nama kecamatan |
| `EKSTENSI` | jpg, jpeg, png, tif, tiff, bmp | Ekstensi file yang diproses |
| `FOLDER_GAGAL` | `"GAGAL"` | Nama folder untuk file gagal |
| `JPEG_QUALITY` | `95` | Kualitas JPEG saat menyimpan ulang |
| `JUDUL_TINGGI` / `JUDUL_LEBAR` | `0.12` / `0.75` | Area OCR judul (proporsi gambar) |
| `ID_TINGGI` / `ID_LEBAR` | `0.12` / `0.50` | Area OCR ID (proporsi gambar) |
| `MAKS_SISI_CROP` | `2200` | Batas ukuran crop untuk OCR (makin kecil makin cepat) |

---

## 2. `rename_manual.py`

Memproses ulang peta di folder `GAGAL` berdasarkan Excel yang sudah Anda isi.

> **Catatan nama file:** di dalam skrip (docstring) dan pesan `rename_peta.py`, skrip ini disebut `perbaiki_gagal.py`. Nama file Anda sekarang `rename_manual.py`. Keduanya sama saja; **pakai nama file yang sebenarnya ada di komputer Anda** pada perintah di bawah, dan pastikan tetap satu folder dengan `rename_peta.py`.

### Langkah penggunaan
1. Jalankan `rename_peta.py` terlebih dahulu hingga muncul `daftar_gagal_*.xlsx`.
2. Buka Excel tersebut. Lihat gambar di folder `GAGAL`, lalu isi kolom **`nama_file_baru`** (kolom kuning) sesuai format di bagian [Format Penamaan File](#format-penamaan-file). Ekstensi (`.jpg`) boleh ditulis atau tidak. Baris yang dikosongkan akan dilewati.
3. **Tutup Excel**, lalu jalankan:

```bat
:: Pakai file Excel tertentu
python rename_manual.py "D:\Peta\Input\daftar_gagal_20261004_174348.xlsx"

:: Pakai folder input → otomatis memilih daftar_gagal_*.xlsx terbaru
python rename_manual.py "D:\Peta\Input"

:: Tanpa argumen: akan ditanya path-nya
python rename_manual.py
```

### Yang dilakukan skrip
Untuk setiap baris yang `nama_file_baru`-nya terisi:
1. Mengambil file dari folder `GAGAL` sesuai `nama_file_lama`.
2. Memvalidasi nama baru (format, awalan `7314`, kode kecamatan dikenal).
3. Memindahkan file ke folder kecamatan dengan nama baru. Jika nama sudah ada, otomatis menjadi `nama (1).jpg`, `nama (2).jpg`, dst. (tidak menimpa).

File dipindah **apa adanya** (tidak dirotasi/di-encode ulang), karena rotasi sudah dilakukan oleh `rename_peta.py`.

### Output
- File berpindah dari `GAGAL\` ke folder kecamatan.
- `log_perbaikan_<waktu>.csv` dengan kolom: `nama_file_lama, nama_file_baru, status, tujuan, catatan`.
- Baris kosong / tidak valid dilewati dan file tetap di `GAGAL\`. Perbaiki Excel lalu jalankan ulang.

---

## 3. `copy_jgw.py`

Menyalin file `.jgw` (JPEG world file, berisi data georeferensi) ke subfolder peta yang punya gambar dengan nama sama.

### Pengaturan (edit di bagian atas file)

```python
BASE = Path(r"D:\New folder (2)\OneDrive\...\01_input")   # ← ubah sesuai lokasi Anda

FOLDER_JGW  = BASE / "02_Atlas JGW Peta"     # sumber file .jgw
FOLDER_PETA = BASE / "01_Scan peta WSS"      # berisi subfolder kecamatan

EKSTENSI_PETA   = {".jpg", ".jpeg"}          # tambah ".png", ".tif" jika perlu
FOLDER_DILEWATI = {"__pycache__", "gagal", "perubahan batas"}   # tidak peka huruf besar/kecil

DRY_RUN = False      # True = simulasi saja (tidak menyalin)
FOLDER_LOG = BASE    # lokasi file log
```

> **Sangat disarankan** set `DRY_RUN = True` pada percobaan pertama, cek ringkasan, lalu ubah ke `False`.

### Cara menjalankan
```bat
python copy_jgw.py
```
Skrip tidak memakai argumen baris perintah; semua pengaturan ada di dalam file. Setelah selesai akan menunggu **Enter** sebelum jendela tertutup.

### Aturan kerja
1. Membaca semua `.jgw` di `FOLDER_JGW` (tidak rekursif).
2. Menelusuri subfolder kecamatan di `FOLDER_PETA` (1 level saja).
3. Jika nama file peta (tanpa ekstensi) **sama** dengan nama `.jgw` (tidak peka huruf besar/kecil), maka `.jgw` disalin ke subfolder itu, dengan nama `<nama peta>.jgw`.
4. Jika `.jgw` sudah ada di tujuan → **dilewati** (tidak menimpa).
5. Menampilkan ringkasan: jumlah dicopy, dilewati, peta tanpa JGW, dan JGW tanpa peta.

### Output
`log_copy_jgw_<waktu>.csv` dengan kolom `Kecamatan, File Peta, File JGW, Status`. Nilai status:

| Status | Arti |
|---|---|
| `DICOPY` | Berhasil disalin |
| `SIMULASI COPY` | Mode `DRY_RUN` (belum disalin) |
| `SUDAH ADA - DILEWATI` | File `.jgw` sudah ada di tujuan |
| `TIDAK ADA JGW` | Peta tidak punya pasangan `.jgw` |
| `TIDAK ADA PETA` | `.jgw` tidak menemukan peta |

---

## Format Penamaan File

| Jenis | Format | Contoh |
|---|---|---|
| WS | `<ID 14 digit>_WS` | `73140800060009_WS` |
| Sub WS (inset) | `<ID 14 digit>_WS-<nomor inset>` | `73140800040010_WS-2` |
| WSS | `<ID 16 digit>_WSS` | `7314080003000701_WSS` |
| Sub WSS (inset) | `<ID 16 digit>_WSS-<nomor inset>` | `7314060010000302_WSS-1` |

Aturan: ID harus diawali `7314`, dan digit ke-5 s/d ke-7 harus kode kecamatan yang terdaftar. Nama duplikat otomatis diberi akhiran ` (1)`, ` (2)`, dst.

---

## Kode Kecamatan

| Kode | Kecamatan |
|---|---|
| 010 | PANCA LAUTANG |
| 020 | TELLU LIMPOE |
| 030 | WATANG PULU |
| 040 | BARANTI |
| 050 | PANCA RIJANG |
| 051 | KULO |
| 060 | MARITENGNGAE |
| 061 | WATANG SIDENRENG |
| 070 | PITU RIAWA |
| 080 | DUAPITUE |
| 081 | PITU RIASE |

Daftar ini ada di variabel `KECAMATAN` pada `rename_peta.py`; ubah di sana bila ada pemekaran/perubahan kode (`rename_manual.py` ikut memakainya).

---

## Pemecahan Masalah

| Masalah | Penyebab / solusi |
|---|---|
| `ModuleNotFoundError: No module named 'easyocr'` (atau `cv2`, `numpy`, `openpyxl`) | Jalankan `pip install easyocr opencv-python numpy openpyxl`. Pastikan venv yang benar sedang aktif. |
| `ModuleNotFoundError: No module named 'rename_peta'` | `rename_manual.py` harus satu folder dengan `rename_peta.py`, dan jangan mengganti nama `rename_peta.py`. |
| `python` tidak dikenali | Python belum masuk PATH. Pasang ulang dengan opsi "Add Python to PATH", atau coba `py` sebagai pengganti `python`. |
| Proses pertama lama / mengunduh file | EasyOCR mengunduh model OCR saat pertama kali jalan. Itu normal, hanya sekali. |
| OCR lambat | Pakai GPU, atau kecilkan `MAKS_SISI_CROP`. |
| Banyak file masuk `GAGAL` | Cek kualitas scan. Sesuaikan area OCR (`JUDUL_*`, `ID_*`) bila letak judul/ID berbeda. Lihat kolom `judul_ocr` dan `catatan` di log. |
| `Folder JGW tidak ditemukan` | Periksa `BASE`, `FOLDER_JGW`, `FOLDER_PETA` di `copy_jgw.py`. Perhatikan tulisan `r"..."` agar backslash aman. |
| `PermissionError` saat menyimpan/memindah | File sedang dibuka di aplikasi lain (mis. Excel, viewer gambar), atau OneDrive sedang sinkron. Tutup dulu lalu ulangi. |
| `rename_manual.py` mengatakan "Format nama tidak valid" | Cek kolom `nama_file_baru`: harus sesuai [format penamaan](#format-penamaan-file). Kolom Excel diformat teks agar ID panjang tidak jadi `7.31E+13`. |
| Excel tidak ditemukan (`daftar_gagal_*.xlsx`) | Excel hanya dibuat bila ada file gagal. Bila memberi path folder, pastikan Excel ada di folder itu, bukan berawalan `~$` (file sementara Excel yang sedang terbuka). |
| JGW "TIDAK ADA PETA" padahal peta ada | Nama peta berbeda dengan nama `.jgw` (mis. peta bernama `xxx (1).jpg`), atau subfolder masuk daftar `FOLDER_DILEWATI`, atau ekstensi peta belum ada di `EKSTENSI_PETA`. |

---

## Catatan Penting

- **`rename_peta.py` menghapus file asal.** Gambar disimpan ulang (dirotasi) di folder tujuan, lalu file aslinya dihapus. **Backup folder scan sebelum menjalankan**, dan lakukan `--dry-run` terlebih dahulu.
- Gambar yang disimpan ulang (di-encode ulang) sebagai JPEG memakai kualitas 95, sehingga ukuran/kualitas sedikit berbeda dari aslinya.
- Hasil OCR tidak 100% akurat. Periksa file di folder hasil dan log CSV (kolom `catatan`), terutama ID dengan catatan "ID terbaca N digit".
- Semua skrip **tidak menimpa** file yang sudah ada (memakai akhiran ` (1)`, ` (2)` atau dilewati).
- File CSV memakai pemisah `;` pada `rename_peta.py` dan `rename_manual.py`, sedangkan `copy_jgw.py` memakai koma. Semuanya berencoding UTF-8 BOM agar terbaca di Excel.
- Path Windows dengan karakter non-ASCII aman diproses (pembacaan/penulisan gambar memakai `np.fromfile` / `tofile`).

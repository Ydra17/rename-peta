# -*- coding: utf-8 -*-
"""
Rename & rotasi peta BPS (WS, Sub WS, WSS, Sub WSS)
Kabupaten Sidenreng Rappang (7314)

Cara pakai (Windows):
    python rename_peta.py "D:\\Peta\\Input"
    python rename_peta.py "D:\\Peta\\Input" --dry-run    (uji coba, tanpa memindah file)
    python rename_peta.py                               (akan ditanya path folder)

Kebutuhan:
    pip install easyocr opencv-python numpy openpyxl
"""

import argparse
import csv
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# KONFIGURASI
# ---------------------------------------------------------------------------
KODE_KAB = "7314"

KECAMATAN = {
    "010": "PANCA LAUTANG",
    "020": "TELLU LIMPOE",
    "030": "WATANG PULU",
    "040": "BARANTI",
    "050": "PANCA RIJANG",
    "051": "KULO",
    "060": "MARITENGNGAE",
    "061": "WATANG SIDENRENG",
    "070": "PITU RIAWA",
    "080": "DUAPITUE",
    "081": "PITU RIASE",
}

EKSTENSI = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}
FOLDER_GAGAL = "GAGAL"
JPEG_QUALITY = 95

# Area yang di-OCR (proporsi terhadap gambar yang sudah tegak)
JUDUL_TINGGI = 0.12   # 12% bagian atas
JUDUL_LEBAR = 0.75    # 75% bagian kiri
ID_TINGGI = 0.12      # 12% bagian atas
ID_LEBAR = 0.50       # 50% bagian kanan
MAKS_SISI_CROP = 2200  # crop diperkecil bila lebih besar dari ini (mempercepat OCR)

# Urutan rotasi yang dicoba: (nama, kode cv2)
ROTASI = [
    ("0", None),
    ("90 searah jarum jam", cv2.ROTATE_90_CLOCKWISE),
    ("90 berlawanan jarum jam", cv2.ROTATE_90_COUNTERCLOCKWISE),
    ("180", cv2.ROTATE_180),
]

# Karakter yang sering salah baca OCR pada angka
SALAH_BACA_ANGKA = str.maketrans({
    "O": "0", "o": "0", "D": "0", "Q": "0", "U": "0",
    "I": "1", "l": "1", "i": "1", "|": "1", "!": "1", "L": "1", "J": "1",
    "Z": "2", "z": "2",
    "S": "5", "s": "5",
    "G": "6", "b": "6",
    "T": "7",
    "B": "8",
    "g": "9", "q": "9",
})


# ---------------------------------------------------------------------------
# UTILITAS FILE (aman untuk path Windows yang mengandung karakter non-ASCII)
# ---------------------------------------------------------------------------
def baca_gambar(path: Path):
    data = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def simpan_gambar(img, path: Path):
    ext = path.suffix.lower()
    params = [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY] if ext in (".jpg", ".jpeg") else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise IOError(f"Gagal encode gambar ke {ext}")
    buf.tofile(str(path))


def nama_unik(folder: Path, nama_dasar: str, ext: str) -> Path:
    """Kembalikan path yang belum terpakai: nama.jpg, nama (1).jpg, nama (2).jpg, ..."""
    kandidat = folder / f"{nama_dasar}{ext}"
    n = 1
    while kandidat.exists():
        kandidat = folder / f"{nama_dasar} ({n}){ext}"
        n += 1
    return kandidat


# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
def buat_reader():
    import easyocr
    try:
        import torch
        pakai_gpu = torch.cuda.is_available()
    except Exception:
        pakai_gpu = False
    print(f"Memuat EasyOCR ({'GPU' if pakai_gpu else 'CPU'})... (run pertama akan mengunduh model)")
    return easyocr.Reader(["en"], gpu=pakai_gpu, verbose=False)


def crop(img, atas, bawah, kiri, kanan):
    h, w = img.shape[:2]
    c = img[int(atas * h):int(bawah * h), int(kiri * w):int(kanan * w)]
    ch, cw = c.shape[:2]
    skala = MAKS_SISI_CROP / max(ch, cw)
    if skala < 1:
        c = cv2.resize(c, (int(cw * skala), int(ch * skala)), interpolation=cv2.INTER_AREA)
    return c


def ocr(reader, img):
    """List (bbox, teks, conf) diurutkan per baris lalu kiri ke kanan."""
    hasil = reader.readtext(img, paragraph=False)

    def kunci(r):
        ys = [p[1] for p in r[0]]
        xs = [p[0] for p in r[0]]
        return (round((min(ys) + max(ys)) / 2 / 25), min(xs))

    return sorted(hasil, key=kunci)


def teks_gabung(hasil):
    return " ".join(r[1] for r in hasil).upper()


# ---------------------------------------------------------------------------
# PARSING
# ---------------------------------------------------------------------------
POLA_PETA = re.compile(r"PETA\s*W\s*[S5]\s*([S5])?(?=[^A-Z]|$)")
POLA_PETA_LONGGAR = re.compile(r"PETA\s*W\s*[S5]")
POLA_INSET = re.compile(r"[I1L]NSET\s*[-–_.:]?\s*([0-9OIL|]{1,3})")


def cari_judul(teks):
    """Return 'WS' / 'WSS' / None dari teks judul."""
    m = POLA_PETA.search(teks)
    if m:
        return "WSS" if m.group(1) else "WS"
    if POLA_PETA_LONGGAR.search(teks):
        # Ada 'PETA WS' tapi diikuti huruf lain; cek apakah 'WSS'
        if re.search(r"PETA\s*W\s*[S5]\s*[S5]", teks):
            return "WSS"
        return "WS"
    return None


def cari_inset(teks):
    """Return (ada_inset, nomor_inset_str atau None)."""
    if not re.search(r"[I1L]NSET", teks):
        return False, None
    m = POLA_INSET.search(teks)
    if not m:
        return True, None
    nomor = m.group(1).translate(SALAH_BACA_ANGKA)
    nomor = re.sub(r"\D", "", nomor)
    return True, (nomor or None)


def cari_id(hasil_ocr, panjang):
    """Cari deret angka yang diawali 7314 dengan panjang minimal `panjang`."""
    kandidat = []

    # 1) per deteksi
    for _, teks, conf in hasil_ocr:
        bersih = re.sub(r"\D", "", teks.replace(" ", "").translate(SALAH_BACA_ANGKA))
        i = bersih.find(KODE_KAB)
        if i >= 0:
            kandidat.append((bersih[i:], conf))

    # 2) cadangan: gabungan semua deteksi
    if not kandidat:
        gabung = "".join(r[1] for r in hasil_ocr).replace(" ", "")
        bersih = re.sub(r"\D", "", gabung.translate(SALAH_BACA_ANGKA))
        i = bersih.find(KODE_KAB)
        if i >= 0:
            kandidat.append((bersih[i:], 0.0))

    kandidat = [k for k in kandidat if len(k[0]) >= panjang]
    if not kandidat:
        return None, ""

    kandidat.sort(key=lambda k: k[1], reverse=True)
    digit, _ = kandidat[0]
    catatan = ""
    if len(digit) > panjang:
        catatan = f"ID terbaca {len(digit)} digit ({digit}), diambil {panjang} digit pertama"
    return digit[:panjang], catatan


def cari_rotasi_dari_id(reader, img):
    """Cadangan bila judul tidak terbaca: cari rotasi di mana ID 7314... terbaca di kanan atas."""
    for nama_rot, kode in ROTASI:
        cand = img if kode is None else cv2.rotate(img, kode)
        id_peta, _ = cari_id(ocr(reader, crop(cand, 0, ID_TINGGI, 1 - ID_LEBAR, 1)), 14)
        if id_peta:
            return cand, nama_rot
    return None, None


# ---------------------------------------------------------------------------
# PROSES SATU FILE
# ---------------------------------------------------------------------------
def proses_file(reader, path: Path):
    """Return dict info. Kunci 'error' terisi bila gagal."""
    info = {"rotasi": "", "jenis": "", "id": "", "inset": "", "kecamatan": "",
            "nama_baru": "", "judul_ocr": "", "catatan": "", "error": ""}

    img = baca_gambar(path)
    if img is None:
        info["error"] = "File gambar tidak bisa dibaca"
        return info, None

    # 1. Cari orientasi: rotasi yang memunculkan 'PETA WS/WSS' di kiri atas
    tegak, jenis_dasar, teks_judul = None, None, ""
    for nama_rot, kode in ROTASI:
        cand = img if kode is None else cv2.rotate(img, kode)
        teks = teks_gabung(ocr(reader, crop(cand, 0, JUDUL_TINGGI, 0, JUDUL_LEBAR)))
        jenis = cari_judul(teks)
        if jenis:
            tegak, jenis_dasar, teks_judul = cand, jenis, teks
            info["rotasi"] = nama_rot
            break

    if tegak is None:
        # Judul tidak terbaca: tetap coba tegakkan peta lewat ID di kanan atas
        info["error"] = "Judul 'PETA WS/WSS' tidak ditemukan di semua rotasi"
        cand, nama_rot = cari_rotasi_dari_id(reader, img)
        if cand is not None:
            info["rotasi"] = nama_rot
            return info, cand
        info["rotasi"] = "tidak terdeteksi"
        return info, None

    info["judul_ocr"] = teks_judul

    # Mulai di sini orientasi sudah benar: bila gagal, gambar tegak tetap dikembalikan

    # 2. Inset
    ada_inset, nomor_inset = cari_inset(teks_judul)
    if ada_inset and not nomor_inset:
        info["error"] = "Ada kata INSET tetapi nomornya tidak terbaca"
        return info, tegak

    jenis_label = {("WS", False): "WS", ("WS", True): "Sub WS",
                   ("WSS", False): "WSS", ("WSS", True): "Sub WSS"}[(jenis_dasar, ada_inset)]
    info["jenis"] = jenis_label
    info["inset"] = nomor_inset or ""

    # 3. ID (14 digit untuk WS, 16 digit untuk WSS)
    panjang = 14 if jenis_dasar == "WS" else 16
    hasil_id = ocr(reader, crop(tegak, 0, ID_TINGGI, 1 - ID_LEBAR, 1))
    id_peta, catatan = cari_id(hasil_id, panjang)
    if not id_peta:
        teks_id = teks_gabung(hasil_id)
        info["error"] = f"ID {panjang} digit tidak ditemukan (OCR: {teks_id[:80]})"
        return info, tegak
    info["id"] = id_peta
    info["catatan"] = catatan

    # 4. Kecamatan dari digit ke-5 s/d 7
    kode_kec = id_peta[4:7]
    if kode_kec not in KECAMATAN:
        info["error"] = f"Kode kecamatan '{kode_kec}' dari ID {id_peta} tidak dikenal"
        return info, tegak
    info["kecamatan"] = f"{kode_kec} {KECAMATAN[kode_kec]}"

    # 5. Nama baru
    nama = f"{id_peta}_{jenis_dasar}"
    if ada_inset:
        nama += f"-{nomor_inset}"
    info["nama_baru"] = nama

    return info, tegak


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Rename & rotasi peta WS/WSS BPS")
    ap.add_argument("folder", nargs="?", help="Folder berisi file peta")
    ap.add_argument("--dry-run", action="store_true",
                    help="Hanya tampilkan hasil, tanpa merotasi/memindah file")
    args = ap.parse_args()

    folder = args.folder
    if not folder:
        folder = input("Masukkan path folder peta (kosongkan = folder script): ").strip().strip('"')
    folder = Path(folder) if folder else Path(__file__).resolve().parent
    if not folder.is_dir():
        print(f"Folder tidak ditemukan: {folder}")
        sys.exit(1)

    files = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() in EKSTENSI)
    if not files:
        print("Tidak ada file gambar di folder tersebut.")
        return

    print(f"Ditemukan {len(files)} file di {folder}")
    if args.dry_run:
        print(">>> MODE DRY-RUN: tidak ada file yang diubah/dipindah <<<")

    reader = buat_reader()
    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = folder / f"log_rename_{waktu}.csv"
    baris_log = []
    jml_ok = jml_gagal = 0

    for i, path in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {path.name} ... ", end="", flush=True)
        try:
            info, tegak = proses_file(reader, path)
        except Exception as e:  # jaga agar 1 file error tidak menghentikan semua
            info, tegak = {"error": f"Error tak terduga: {e}"}, None

        ext = path.suffix.lower()
        if info.get("error"):
            jml_gagal += 1
            tujuan = folder / FOLDER_GAGAL / path.name
            if not args.dry_run:
                (folder / FOLDER_GAGAL).mkdir(exist_ok=True)
                tujuan = nama_unik(folder / FOLDER_GAGAL, path.stem, ext)
                if tegak is not None:
                    # rotasi dulu, baru dipindah ke GAGAL
                    simpan_gambar(tegak, tujuan)
                    path.unlink()
                else:
                    shutil.move(str(path), str(tujuan))
            rot = info.get("rotasi") or "tidak terdeteksi"
            if tegak is None:
                rot += ", tidak dirotasi"
            print(f"GAGAL -> {info['error']} (rotasi {rot})")
            status = "GAGAL"
        else:
            jml_ok += 1
            folder_kec = folder / info["kecamatan"]
            if args.dry_run:
                tujuan = folder_kec / f"{info['nama_baru']}{ext}"
            else:
                folder_kec.mkdir(exist_ok=True)
                tujuan = nama_unik(folder_kec, info["nama_baru"], ext)
                simpan_gambar(tegak, tujuan)
                path.unlink()
            print(f"OK -> {info['kecamatan']}\\{tujuan.name} (rotasi {info['rotasi']})")
            status = "OK"

        baris_log.append({
            "file_asal": path.name,
            "status": status,
            "jenis": info.get("jenis", ""),
            "id": info.get("id", ""),
            "inset": info.get("inset", ""),
            "kecamatan": info.get("kecamatan", ""),
            "tujuan": str(tujuan.relative_to(folder)),
            "rotasi": info.get("rotasi", ""),
            "judul_ocr": info.get("judul_ocr", ""),
            "catatan": info.get("catatan", "") or info.get("error", ""),
        })

    with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(baris_log[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(baris_log)

    # Excel daftar file gagal (kolom nama_file_baru diisi manual)
    excel_path = None
    gagal = [b for b in baris_log if b["status"] == "GAGAL"]
    if gagal and not args.dry_run:
        excel_path = folder / f"daftar_gagal_{waktu}.xlsx"
        buat_excel_gagal(excel_path, [Path(b["tujuan"]).name for b in gagal])

    print("\nSelesai.")
    print(f"  Berhasil : {jml_ok}")
    print(f"  Gagal    : {jml_gagal}" + (f"  (lihat folder {FOLDER_GAGAL})" if jml_gagal else ""))
    print(f"  Log      : {log_path.name}")
    if excel_path:
        print(f"  Excel    : {excel_path.name}  <- isi kolom nama_file_baru, lalu jalankan perbaiki_gagal.py")


def buat_excel_gagal(path: Path, nama_files):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "gagal"
    ws.append(["no", "nama_file_lama", "nama_file_baru"])
    for i, nama in enumerate(nama_files, 1):
        ws.append([i, nama, None])

    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", start_color="1F4E78")
        c.alignment = Alignment(horizontal="center")
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 3).fill = PatternFill("solid", start_color="FFF2CC")  # kolom yang diisi manual
        ws.cell(r, 3).number_format = "@"  # teks, agar ID panjang tidak jadi 7.31E+13
    ws.column_dimensions["A"].width = 6
    ws.column_dimensions["B"].width = 40
    ws.column_dimensions["C"].width = 40
    ws.freeze_panes = "A2"
    wb.save(path)


if __name__ == "__main__":
    main()
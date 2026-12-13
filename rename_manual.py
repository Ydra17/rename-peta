# -*- coding: utf-8 -*-
"""
Proses ulang peta yang GAGAL berdasarkan Excel daftar_gagal_*.xlsx
(kolom nama_file_baru sudah diisi manual).

Untuk setiap baris yang nama_file_baru-nya terisi:
  1. Ambil file dari folder GAGAL (sesuai nama_file_lama)
  2. Validasi nama baru (format sama dengan rename_peta.py)
  3. Pindahkan ke folder kecamatan dengan nama baru (tidak menimpa, pakai (1), (2), ...)
     File dipindah apa adanya (tidak dirotasi/di-encode ulang), karena rotasi
     sudah ditangani oleh rename_peta.py.
Baris yang kosong / tidak valid dilewati, file tetap di GAGAL.

Cara pakai (Windows):
    python perbaiki_gagal.py "D:\\Peta\\Input\\daftar_gagal_20261004_174348.xlsx"
    python perbaiki_gagal.py "D:\\Peta\\Input"          (pakai Excel daftar_gagal terbaru)

File ini harus berada di folder yang sama dengan rename_peta.py.
"""

import argparse
import csv
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from rename_peta import KECAMATAN, FOLDER_GAGAL, nama_unik

POLA_NAMA = re.compile(r"^(?:(\d{14})_WS|(\d{16})_WSS)(?:-(\d+))?$")


def validasi_nama(nama: str):
    """Return (nama_bersih, kode_kecamatan, pesan_error)."""
    nama = nama.strip()
    nama = re.sub(r"\.(jpe?g|png|tiff?|bmp)$", "", nama, flags=re.I)  # buang ekstensi jika ditulis
    m = POLA_NAMA.match(nama)
    if not m:
        return None, None, ("Format nama tidak valid (contoh benar: 73140800060009_WS, "
                            "73140800040010_WS-2, 7314080003000701_WSS, 7314060010000302_WSS-1)")
    id_peta = m.group(1) or m.group(2)
    if not id_peta.startswith("7314"):
        return None, None, f"ID {id_peta} tidak diawali 7314"
    kode = id_peta[4:7]
    if kode not in KECAMATAN:
        return None, None, f"Kode kecamatan '{kode}' tidak dikenal"
    return nama, kode, ""


def baca_excel(path: Path):
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    header = [str(c.value).strip().lower() if c.value is not None else "" for c in ws[1]]
    try:
        i_lama = header.index("nama_file_lama")
        i_baru = header.index("nama_file_baru")
    except ValueError:
        print("Excel harus punya kolom 'nama_file_lama' dan 'nama_file_baru' di baris pertama.")
        sys.exit(1)
    baris = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        lama = row[i_lama] if i_lama < len(row) else None
        baru = row[i_baru] if i_baru < len(row) else None
        if lama is None or str(lama).strip() == "":
            continue
        if isinstance(baru, float) and baru.is_integer():  # jaga-jaga bila Excel menyimpan angka
            baru = int(baru)
        baris.append((str(lama).strip(), "" if baru is None else str(baru).strip()))
    return baris


def main():
    ap = argparse.ArgumentParser(description="Proses ulang peta GAGAL dari Excel")
    ap.add_argument("excel", nargs="?", help="Path Excel daftar_gagal, atau folder input")
    args = ap.parse_args()

    p = args.excel
    if not p:
        p = input("Masukkan path Excel daftar_gagal (atau folder input): ").strip().strip('"')
    p = Path(p) if p else Path(__file__).resolve().parent

    if p.is_dir():
        kandidat = sorted(p.glob("daftar_gagal_*.xlsx"), key=lambda x: x.stat().st_mtime)
        kandidat = [k for k in kandidat if not k.name.startswith("~$")]
        if not kandidat:
            print(f"Tidak ada file daftar_gagal_*.xlsx di {p}")
            sys.exit(1)
        excel = kandidat[-1]
    else:
        excel = p
    if not excel.is_file():
        print(f"File Excel tidak ditemukan: {excel}")
        sys.exit(1)

    folder = excel.parent
    folder_gagal = folder / FOLDER_GAGAL
    print(f"Excel  : {excel.name}")
    print(f"Folder : {folder}")

    baris = baca_excel(excel)
    terisi = [(l, b) for l, b in baris if b]
    print(f"{len(baris)} baris, {len(terisi)} sudah diisi nama baru.")
    if not terisi:
        return

    log = []
    jml_ok = jml_lewat = 0

    for i, (lama, baru) in enumerate(baris, 1):
        print(f"[{i}/{len(baris)}] {lama} ... ", end="", flush=True)
        status, tujuan, catatan = "DILEWATI", "", ""

        sumber = folder_gagal / lama
        if not baru:
            catatan = "nama_file_baru kosong"
        elif not sumber.is_file():
            catatan = f"File tidak ditemukan di folder {FOLDER_GAGAL}"
        else:
            nama, kode, err = validasi_nama(baru)
            if err:
                catatan = err
            else:
                folder_kec = folder / f"{kode} {KECAMATAN[kode]}"
                folder_kec.mkdir(exist_ok=True)
                path_baru = nama_unik(folder_kec, nama, sumber.suffix.lower())
                shutil.move(str(sumber), str(path_baru))
                status = "OK"
                tujuan = str(path_baru.relative_to(folder))

        if status == "OK":
            jml_ok += 1
            print(f"OK -> {tujuan}")
        else:
            jml_lewat += 1
            print(f"DILEWATI -> {catatan}")
        log.append({"nama_file_lama": lama, "nama_file_baru": baru, "status": status,
                    "tujuan": tujuan, "catatan": catatan})

    waktu = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = folder / f"log_perbaikan_{waktu}.csv"
    with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(log[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(log)

    print("\nSelesai.")
    print(f"  Berhasil  : {jml_ok}")
    print(f"  Dilewati  : {jml_lewat}")
    print(f"  Log       : {log_path.name}")


if __name__ == "__main__":
    main()
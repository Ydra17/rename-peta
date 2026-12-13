"""
Copy file .jgw ke subfolder peta yang memiliki file peta dengan nama sama.

Alur:
1. Baca semua .jgw di folder sumber.
2. Telusuri subfolder kecamatan di folder peta (1 level, tanpa subfolder lagi).
3. Jika nama file peta (tanpa ekstensi) sama dengan nama .jgw -> copy .jgw ke subfolder itu.
4. Jika .jgw sudah ada di tujuan -> dilewati.
5. Tampilkan ringkasan dan simpan log CSV.
"""

import csv
import shutil
from datetime import datetime
from pathlib import Path

# ================== PENGATURAN ==================
BASE = Path(r"D:\New folder (2)\OneDrive\00 FOLDER KANTOR\16 PENGOLAHAN PETA SENSUS EKONOMI\05 FOLDER PENGOLAHAN\01_input")

FOLDER_JGW = BASE / "02_Atlas JGW Peta"
FOLDER_PETA = BASE / "01_Scan peta WSS"

# Ekstensi file peta yang diproses (tambahkan jika perlu, mis. ".png", ".tif")
EKSTENSI_PETA = {".jpg", ".jpeg"}

# Subfolder yang dilewati (tidak peka huruf besar/kecil)
FOLDER_DILEWATI = {"__pycache__", "gagal", "perubahan batas"}

# True = hanya simulasi (tidak menyalin apa pun), False = benar-benar menyalin
DRY_RUN = False

# Lokasi file log
FOLDER_LOG = BASE
# ================================================


def main():
    if not FOLDER_JGW.is_dir():
        print(f"[ERROR] Folder JGW tidak ditemukan: {FOLDER_JGW}")
        return
    if not FOLDER_PETA.is_dir():
        print(f"[ERROR] Folder peta tidak ditemukan: {FOLDER_PETA}")
        return

    # 1. Kumpulkan file .jgw -> {nama_lower: Path}
    jgw_files = {
        f.stem.lower(): f
        for f in FOLDER_JGW.iterdir()
        if f.is_file() and f.suffix.lower() == ".jgw"
    }
    print(f"Jumlah file .jgw di folder sumber: {len(jgw_files)}")

    log_rows = []
    jgw_terpakai = set()
    peta_tanpa_jgw = []
    jml_copy = jml_lewati = 0

    # 2. Telusuri subfolder kecamatan
    for sub in sorted(FOLDER_PETA.iterdir()):
        if not sub.is_dir():
            continue
        if sub.name.strip().lower() in FOLDER_DILEWATI:
            print(f"[SKIP FOLDER] {sub.name}")
            continue

        for peta in sorted(sub.iterdir()):
            if not peta.is_file() or peta.suffix.lower() not in EKSTENSI_PETA:
                continue

            key = peta.stem.lower()
            jgw = jgw_files.get(key)

            if jgw is None:
                peta_tanpa_jgw.append(peta)
                log_rows.append([sub.name, peta.name, "", "TIDAK ADA JGW"])
                continue

            jgw_terpakai.add(key)
            tujuan = sub / (peta.stem + ".jgw")

            # 3/4. Copy atau lewati jika sudah ada
            if tujuan.exists():
                jml_lewati += 1
                status = "SUDAH ADA - DILEWATI"
            else:
                if not DRY_RUN:
                    shutil.copy2(jgw, tujuan)
                jml_copy += 1
                status = "SIMULASI COPY" if DRY_RUN else "DICOPY"

            log_rows.append([sub.name, peta.name, jgw.name, status])
            print(f"[{status}] {jgw.name} -> {sub.name}")

    jgw_tanpa_peta = sorted(f.name for k, f in jgw_files.items() if k not in jgw_terpakai)
    for nama in jgw_tanpa_peta:
        log_rows.append(["", "", nama, "TIDAK ADA PETA"])

    # 5. Ringkasan
    print("\n================ RINGKASAN ================")
    if DRY_RUN:
        print("MODE SIMULASI - tidak ada file yang disalin")
    print(f"JGW dicopy              : {jml_copy}")
    print(f"JGW dilewati (sudah ada): {jml_lewati}")
    print(f"Peta tanpa JGW          : {len(peta_tanpa_jgw)}")
    print(f"JGW tanpa peta          : {len(jgw_tanpa_peta)}")

    if peta_tanpa_jgw:
        print("\nPeta yang tidak punya JGW:")
        for p in peta_tanpa_jgw:
            print(f"  - {p.parent.name}\\{p.name}")
    if jgw_tanpa_peta:
        print("\nJGW yang tidak menemukan peta:")
        for n in jgw_tanpa_peta:
            print(f"  - {n}")

    # Simpan log
    log_path = FOLDER_LOG / f"log_copy_jgw_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with open(log_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Kecamatan", "File Peta", "File JGW", "Status"])
        w.writerows(log_rows)
    print(f"\nLog disimpan: {log_path}")


if __name__ == "__main__":
    main()
    input("\nTekan Enter untuk keluar...")
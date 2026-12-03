import json
import os
import tkinter as tk
import tkinter.font as tkfont
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from tkinter import filedialog, messagebox, ttk

try:
    import mysql.connector
except ImportError:
    _akar = tk.Tk()
    _akar.withdraw()
    messagebox.showerror("Pustaka belum terpasang",
                         "Pustaka penghubung MySQL belum terpasang.\n\n"
                         "Buka cmd lalu jalankan:\n    pip install mysql-connector-python")
    raise SystemExit(1)

KONEKSI = {"host": "localhost", "port": 3306, "user": "root", "password": "", "database": "pegadaian"}
FILE_KONEKSI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "koneksi_mysql.json")

SATUAN_TAKSIRAN = 10_000_000

NAMA_APLIKASI = "SIGADAI"                    # nama aplikasi (bebas diganti)
NAMA_UNIT = "Unit Layanan Gadai Pegadaian"
LEBAR_DOKUMEN = 58                          # lebar SBG/kwitansi dalam karakter

STATUS_AKTIF, STATUS_LUNAS = 1, 2
ROLE_PENAKSIR, ROLE_KASIR = 1, 2

# ---------------------------------------------------------------------------
# 1. SKEMA BASIS DATA (hasil normalisasi 3NF)
# ---------------------------------------------------------------------------
SKEMA = """
CREATE TABLE IF NOT EXISTS STATUS_AKAD (
    StatusAkad        INT PRIMARY KEY,
    status_akad_info  VARCHAR(30) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS ROLE_PEGAWAI (
    RolePegawai        INT PRIMARY KEY,
    role_pegawai_info  VARCHAR(30) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS NASABAH (
    IDNasabah    VARCHAR(10) PRIMARY KEY,
    NamaNasabah  VARCHAR(100) NOT NULL,
    NoKTP        VARCHAR(20) NOT NULL UNIQUE,
    NoHP         VARCHAR(20),
    Alamat       VARCHAR(200)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS PEGAWAI (
    IDPegawai    VARCHAR(10) PRIMARY KEY,
    NamaPegawai  VARCHAR(100) NOT NULL,
    RolePegawai  INT NOT NULL,
    FOREIGN KEY (RolePegawai) REFERENCES ROLE_PEGAWAI(RolePegawai)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS KATEGORI_BARANG (
    IDKategori          VARCHAR(10) PRIMARY KEY,
    NamaKategori        VARCHAR(100) NOT NULL,
    TarifSewaModalPerHari  DECIMAL(12,2) NOT NULL CHECK (TarifSewaModalPerHari >= 0)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS BARANG_JAMINAN (
    IDBarang       VARCHAR(10) PRIMARY KEY,
    NamaBarang     VARCHAR(100) NOT NULL,
    NilaiTaksiran  DECIMAL(15,2) NOT NULL CHECK (NilaiTaksiran > 0),
    IDKategori     VARCHAR(10) NOT NULL,
    FOREIGN KEY (IDKategori) REFERENCES KATEGORI_BARANG(IDKategori)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS PERJANJIAN_GADAI (
    NoPerjanjian   VARCHAR(10) PRIMARY KEY,
    TglGadai       DATE NOT NULL,
    TglJatuhTempo  DATE NOT NULL,
    TotalPinjaman  DECIMAL(15,2) NOT NULL CHECK (TotalPinjaman > 0),
    CONSTRAINT chk_perjanjian_tanggal CHECK (TglJatuhTempo > TglGadai),
    StatusAkad     INT NOT NULL,
    IDNasabah      VARCHAR(10) NOT NULL,
    IDPegawai      VARCHAR(10) NOT NULL,
    FOREIGN KEY (StatusAkad) REFERENCES STATUS_AKAD(StatusAkad),
    FOREIGN KEY (IDNasabah)  REFERENCES NASABAH(IDNasabah),
    FOREIGN KEY (IDPegawai)  REFERENCES PEGAWAI(IDPegawai)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS DETAIL_GADAI (
    NoPerjanjian         VARCHAR(10) NOT NULL,
    IDBarang             VARCHAR(10) NOT NULL,
    NilaiPinjamanBarang  DECIMAL(15,2) NOT NULL CHECK (NilaiPinjamanBarang > 0),
    PRIMARY KEY (NoPerjanjian, IDBarang),
    FOREIGN KEY (NoPerjanjian) REFERENCES PERJANJIAN_GADAI(NoPerjanjian),
    FOREIGN KEY (IDBarang)     REFERENCES BARANG_JAMINAN(IDBarang)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS PEMBAYARAN_ANGSURAN (
    NoKwitansi          VARCHAR(10) PRIMARY KEY,
    TglBayar            DATE NOT NULL,
    AngsuranPokok       DECIMAL(15,2) NOT NULL CHECK (AngsuranPokok >= 0),
    SewaModalDibayar  DECIMAL(15,2) NOT NULL CHECK (SewaModalDibayar >= 0),
    DendaAdmin          DECIMAL(15,2) NOT NULL CHECK (DendaAdmin >= 0),
    NoPerjanjian        VARCHAR(10) NOT NULL,
    IDPegawai           VARCHAR(10) NOT NULL,
    FOREIGN KEY (NoPerjanjian) REFERENCES PERJANJIAN_GADAI(NoPerjanjian),
    FOREIGN KEY (IDPegawai)    REFERENCES PEGAWAI(IDPegawai)
) ENGINE=InnoDB
"""

# Data contoh, sama dengan lembar 3NF pada file Excel rancangan.
DATA_AWAL = {
    "STATUS_AKAD": [(1, "Aktif"), (2, "Lunas")],
    "ROLE_PEGAWAI": [(1, "Penaksir"), (2, "Kasir")],
    "NASABAH": [
        ("N01", "Made Adhiyaksa", "51080101010001", "081234567890", "Singaraja, Bali"),
        ("N02", "Ni Putu Ayu", "51080102020002", "081987654321", "Denpasar, Bali"),
        ("N03", "I Wayan Soma", "51080103030003", "087865432109", "Buleleng, Bali"),
    ],
    "PEGAWAI": [("P01", "Gede Rama", 1), ("P02", "Luh Shinta", 2)],
    "KATEGORI_BARANG": [
        ("KAT01", "Emas & Perhiasan", 1000),
        ("KAT02", "Elektronik", 1500),
        ("KAT03", "Kendaraan", 2000),
    ],
    "BARANG_JAMINAN": [
        ("B01", "Cincin Emas 10 Gram", 12000000, "KAT01"),
        ("B02", "Laptop ASUS ROG", 15000000, "KAT02"),
        ("B03", "HP Samsung S21 FE", 5000000, "KAT02"),
        ("B04", "Honda Vario 160cc", 20000000, "KAT03"),
        ("B05", "Emas Batangan 25 Gram", 30000000, "KAT01"),
        ("B06", "MacBook Pro M2", 22000000, "KAT02"),
        ("B07", "iPhone 15 Pro", 16000000, "KAT02"),
        ("B08", "Honda PCX 160cc", 32000000, "KAT03"),
    ],
    "PERJANJIAN_GADAI": [
        ("SBG001", "2026-09-01", "2026-10-01", 10000000, 2, "N01", "P01"),
        ("SBG002", "2026-09-15", "2026-10-15", 12000000, 1, "N02", "P01"),
        ("SBG003", "2026-10-01", "2026-11-01", 15000000, 1, "N01", "P01"),
        ("SBG004", "2026-10-10", "2026-11-10", 25000000, 1, "N03", "P01"),
        ("SBG005", "2026-10-15", "2026-11-15", 25000000, 1, "N02", "P01"),
        ("SBG006", "2026-10-20", "2026-11-20", 24000000, 1, "N01", "P01"),
    ],
    "DETAIL_GADAI": [
        ("SBG001", "B01", 10000000), ("SBG002", "B02", 8000000),
        ("SBG002", "B03", 4000000), ("SBG003", "B04", 15000000),
        ("SBG004", "B05", 25000000), ("SBG005", "B06", 15000000),
        ("SBG005", "B07", 10000000), ("SBG006", "B08", 24000000),
    ],
    "PEMBAYARAN_ANGSURAN": [
        ("KW001", "2026-10-01", 10000000, 120000, 0, "SBG001", "P02"),
        ("KW002", "2026-10-15", 2000000, 180000, 0, "SBG002", "P02"),
        ("KW003", "2026-10-25", 5000000, 3000, 0, "SBG004", "P02"),
    ],
}


# ---------------------------------------------------------------------------
# 2. LAPISAN DATA & ATURAN BISNIS
# ---------------------------------------------------------------------------
def muat_koneksi():
    """Pengaturan koneksi: bawaan di atas, ditimpa isi koneksi_mysql.json bila ada."""
    cfg = dict(KONEKSI)
    try:
        with open(FILE_KONEKSI, encoding="utf-8") as berkas:
            cfg.update(json.load(berkas))
    except (OSError, ValueError):
        pass
    return cfg


def simpan_koneksi(cfg):
    with open(FILE_KONEKSI, "w", encoding="utf-8") as berkas:
        json.dump(cfg, berkas, indent=2)


def pesan_galat(e):
    """Mengubah galat MySQL menjadi pesan yang mudah dipahami."""
    if e.errno == 1045:
        return "User atau password MySQL salah. Pakai password yang sama dengan di MySQL Workbench."
    if e.errno in (2002, 2003, 2005):
        return "MySQL Server tidak dapat dihubungi. Pastikan server sudah berjalan dan host/port benar."
    if e.errno in (1044, 1142):
        return "User MySQL ini tidak punya izin membuat atau memakai database tersebut."
    return f"Galat MySQL: {e.msg}"


class Baris(tuple):
    """Satu baris hasil query. Bisa dibaca dengan nomor kolom r[0] maupun nama kolom r["Nama"]."""

    def __new__(cls, nilai, kolom):
        baris = super().__new__(cls, nilai)
        baris.kolom = kolom
        return baris

    def __getitem__(self, kunci):
        if isinstance(kunci, str):
            kunci = self.kolom.index(kunci)
        return super().__getitem__(kunci)

    def keys(self):
        return self.kolom


class Database:
    def __init__(self, koneksi=None):
        cfg = dict(koneksi or muat_koneksi())
        nama_db = str(cfg.pop("database", "pegadaian")).strip()
        if not nama_db.replace("_", "").isalnum():
            raise ValueError("Nama database hanya boleh berisi huruf, angka, dan garis bawah.")
        # 1) masuk ke server, buat database bila belum ada
        awal = mysql.connector.connect(connection_timeout=5, **cfg)
        kursor = awal.cursor()
        kursor.execute(f"CREATE DATABASE IF NOT EXISTS `{nama_db}` CHARACTER SET utf8mb4")
        kursor.close()
        awal.close()
        # 2) sambung ke database itu. autocommit=True agar perubahan yang dibuat dari
        #    MySQL Workbench langsung terbaca aplikasi (dan sebaliknya).
        self.conn = mysql.connector.connect(database=nama_db, autocommit=True, connection_timeout=5, **cfg)
        self.nama = f"{nama_db} @ {cfg.get('host')}"
        for perintah in SKEMA.split(";"):
            if perintah.strip():
                self.jalankan(perintah).close()
        self.migrasi()
        if self.query("SELECT COUNT(*) FROM STATUS_AKAD")[0][0] == 0:
            with self.transaksi():
                for tabel, baris in DATA_AWAL.items():
                    tanda = ",".join("?" * len(baris[0]))
                    for b in baris:
                        self.jalankan(f"INSERT INTO {tabel} VALUES ({tanda})", b)

    def migrasi(self):
        """Menyesuaikan database versi lama (kolom Ijarah, peran 'Bank') ke struktur sekarang.
        Pada database baru fungsi ini tidak mengubah apa pun."""
        ganti = [("KATEGORI_BARANG", "TarifIjarahPerHari", "TarifSewaModalPerHari", "DECIMAL(12,2) NOT NULL"),
                 ("PEMBAYARAN_ANGSURAN", "BiayaIjarahDibayar", "SewaModalDibayar", "DECIMAL(15,2) NOT NULL")]
        try:
            for tabel, lama, baru, tipe in ganti:
                if not self.query("SELECT 1 FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
                                  "AND TABLE_NAME = ? AND COLUMN_NAME = ?", (tabel, lama)):
                    continue
                # constraint CHECK yang menyebut kolom lama harus dilepas dulu sebelum kolom diganti nama
                for (nama,) in self.query(
                        "SELECT c.CONSTRAINT_NAME FROM information_schema.CHECK_CONSTRAINTS c "
                        "JOIN information_schema.TABLE_CONSTRAINTS t ON t.CONSTRAINT_SCHEMA = c.CONSTRAINT_SCHEMA "
                        "AND t.CONSTRAINT_NAME = c.CONSTRAINT_NAME WHERE c.CONSTRAINT_SCHEMA = DATABASE() "
                        "AND t.TABLE_NAME = ? AND c.CHECK_CLAUSE LIKE ?", (tabel, f"%{lama}%")):
                    self.jalankan(f"ALTER TABLE {tabel} DROP CHECK `{nama}`").close()
                self.jalankan(f"ALTER TABLE {tabel} CHANGE {lama} {baru} {tipe}").close()
                self.jalankan(f"ALTER TABLE {tabel} ADD CHECK ({baru} >= 0)").close()
            if not self.query("SELECT 1 FROM information_schema.TABLE_CONSTRAINTS WHERE CONSTRAINT_SCHEMA = "
                              "DATABASE() AND CONSTRAINT_NAME = 'chk_perjanjian_tanggal'"):
                self.jalankan("ALTER TABLE PERJANJIAN_GADAI ADD CONSTRAINT chk_perjanjian_tanggal "
                              "CHECK (TglJatuhTempo > TglGadai)").close()
            for lama, baru in (("Penaksir Bank", "Penaksir"), ("Teller Bank", "Kasir")):
                self.jalankan("UPDATE ROLE_PEGAWAI SET role_pegawai_info = ? WHERE role_pegawai_info = ?",
                              (baru, lama)).close()
        except mysql.connector.Error as e:
            raise ValueError("Database versi lama tidak dapat disesuaikan otomatis (" + str(e.msg) + "). "
                             "Hapus schema-nya di Workbench (DROP DATABASE), lalu hubungkan lagi.")

    def jalankan(self, sql, param=()):
        """Menjalankan satu perintah SQL. Tanda ? diganti %s (penanda parameter MySQL)."""
        if not self.conn.in_transaction:
            self.conn.ping(reconnect=True, attempts=2, delay=0)
        kursor = self.conn.cursor()
        kursor.execute(sql.replace("?", "%s"), tuple(param))
        return kursor

    def query(self, sql, param=()):
        """SELECT -> daftar Baris. DECIMAL dijadikan float dan DATE dijadikan teks TTTT-BB-HH."""
        kursor = self.jalankan(sql, param)
        kolom = [k[0] for k in kursor.description]
        hasil = [Baris([float(x) if isinstance(x, Decimal) else x.isoformat() if isinstance(x, date) else x
                        for x in baris], kolom) for baris in kursor.fetchall()]
        kursor.close()
        return hasil

    @contextmanager
    def transaksi(self):
        """Beberapa perintah sebagai satu kesatuan: tersimpan semua, atau batal semua."""
        self.conn.ping(reconnect=True, attempts=2, delay=0)
        self.conn.start_transaction()
        try:
            yield
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def id_baru(self, tabel, kolom, awalan, lebar):
        """Membuat ID berikutnya, mis. N03 -> N04, SBG006 -> SBG007."""
        terbesar = 0
        for (nilai,) in self.query(f"SELECT {kolom} FROM {tabel}"):
            angka = nilai.strip()[len(awalan):]
            if angka.isdigit():
                terbesar = max(terbesar, int(angka))
        return f"{awalan}{terbesar + 1:0{lebar}d}"

    # ---- data master ----
    def tambah_nasabah(self, nama, ktp, hp, alamat):
        if not nama.strip() or not ktp.strip():
            raise ValueError("Nama dan No. KTP wajib diisi.")
        if not ktp.strip().isdigit():
            raise ValueError("No. KTP hanya boleh berisi angka.")
        if self.query("SELECT 1 FROM NASABAH WHERE NoKTP = ?", (ktp.strip(),)):
            raise ValueError("No. KTP sudah terdaftar.")
        idn = self.id_baru("NASABAH", "IDNasabah", "N", 2)
        with self.transaksi():
            self.jalankan("INSERT INTO NASABAH VALUES (?,?,?,?,?)",
                              (idn, nama.strip(), ktp.strip(), hp.strip(), alamat.strip()))
        return idn

    def tambah_pegawai(self, nama, role):
        if not nama.strip():
            raise ValueError("Nama pegawai wajib diisi.")
        idp = self.id_baru("PEGAWAI", "IDPegawai", "P", 2)
        with self.transaksi():
            self.jalankan("INSERT INTO PEGAWAI VALUES (?,?,?)", (idp, nama.strip(), role))
        return idp

    def tambah_kategori(self, nama, tarif):
        if not nama.strip():
            raise ValueError("Nama kategori wajib diisi.")
        if tarif < 0:
            raise ValueError("Tarif sewa modal tidak boleh negatif.")
        idk = self.id_baru("KATEGORI_BARANG", "IDKategori", "KAT", 2)
        with self.transaksi():
            self.jalankan("INSERT INTO KATEGORI_BARANG VALUES (?,?,?)", (idk, nama.strip(), tarif))
        return idk

    def hapus(self, tabel, kolom, nilai):
        try:
            with self.transaksi():
                self.jalankan(f"DELETE FROM {tabel} WHERE {kolom} = ?", (nilai,))
        except mysql.connector.IntegrityError:
            raise ValueError("Data tidak dapat dihapus karena masih dipakai oleh data lain.")

    # ---- transaksi gadai ----
    def buat_perjanjian(self, id_nasabah, id_pegawai, tgl_gadai, tgl_jatuh_tempo, barang):
        """barang = daftar (NamaBarang, IDKategori, NilaiTaksiran, NilaiPinjamanBarang)."""
        if not barang:                                                    # R5
            raise ValueError("Perjanjian gadai wajib memuat minimal satu barang jaminan.")
        peg = self.query("SELECT RolePegawai FROM PEGAWAI WHERE IDPegawai = ?", (id_pegawai,))
        if not peg or peg[0][0] != ROLE_PENAKSIR:                         # R3
            raise ValueError("Perjanjian gadai harus dicatat oleh Penaksir.")
        if tgl_jatuh_tempo <= tgl_gadai:
            raise ValueError("Tanggal jatuh tempo harus setelah tanggal gadai.")
        for nama, _, taksiran, pinjaman in barang:                        # R6
            if not nama.strip():
                raise ValueError("Nama barang wajib diisi.")
            if taksiran <= 0 or pinjaman <= 0:
                raise ValueError("Nilai taksiran dan nilai pinjaman harus lebih dari 0.")
            if pinjaman > taksiran:
                raise ValueError(f"Pinjaman '{nama}' melebihi nilai taksirannya.")
        total = sum(b[3] for b in barang)          # TotalPinjaman = nilai turunan
        with self.transaksi():                            # satu transaksi: semua atau batal
            no = self.id_baru("PERJANJIAN_GADAI", "NoPerjanjian", "SBG", 3)
            self.jalankan("INSERT INTO PERJANJIAN_GADAI VALUES (?,?,?,?,?,?,?)",
                              (no, tgl_gadai.isoformat(), tgl_jatuh_tempo.isoformat(),
                               total, STATUS_AKTIF, id_nasabah, id_pegawai))
            for nama, id_kat, taksiran, pinjaman in barang:
                idb = self.id_baru("BARANG_JAMINAN", "IDBarang", "B", 2)
                self.jalankan("INSERT INTO BARANG_JAMINAN VALUES (?,?,?,?)",
                                  (idb, nama.strip(), taksiran, id_kat))
                self.jalankan("INSERT INTO DETAIL_GADAI VALUES (?,?,?)", (no, idb, pinjaman))
        return no

    def sisa_pokok(self, no):
        total = self.query("SELECT TotalPinjaman FROM PERJANJIAN_GADAI WHERE NoPerjanjian = ?", (no,))[0][0]
        bayar = self.query("SELECT COALESCE(SUM(AngsuranPokok), 0) FROM PEMBAYARAN_ANGSURAN "
                           "WHERE NoPerjanjian = ?", (no,))[0][0]
        return total - bayar

    def hitung_sewa_modal(self, no, tgl_bayar):
        """Sewa modal sejak pembayaran terakhir (atau sejak tanggal gadai) s.d. tgl_bayar."""
        awal = self.query(
            "SELECT COALESCE((SELECT MAX(TglBayar) FROM PEMBAYARAN_ANGSURAN WHERE NoPerjanjian = ?), "
            "TglGadai) FROM PERJANJIAN_GADAI WHERE NoPerjanjian = ?", (no, no))[0][0]
        hari = max((tgl_bayar - date.fromisoformat(awal)).days, 0)
        per_hari = self.query(
            "SELECT COALESCE(SUM(k.TarifSewaModalPerHari * b.NilaiTaksiran / ?), 0) "
            "FROM DETAIL_GADAI d JOIN BARANG_JAMINAN b ON b.IDBarang = d.IDBarang "
            "JOIN KATEGORI_BARANG k ON k.IDKategori = b.IDKategori "
            "WHERE d.NoPerjanjian = ?", (SATUAN_TAKSIRAN, no))[0][0]
        return hari, round(per_hari * hari)

    def bayar(self, no, id_pegawai, tgl_bayar, pokok, sewa, denda):
        akad = self.query("SELECT StatusAkad, TglGadai FROM PERJANJIAN_GADAI WHERE NoPerjanjian = ?", (no,))
        if not akad:
            raise ValueError("Perjanjian gadai tidak ditemukan.")
        if akad[0]["StatusAkad"] == STATUS_LUNAS:
            raise ValueError("Perjanjian ini sudah lunas.")
        peg = self.query("SELECT RolePegawai FROM PEGAWAI WHERE IDPegawai = ?", (id_pegawai,))
        if not peg or peg[0][0] != ROLE_KASIR:                           # R9
            raise ValueError("Pembayaran harus dicatat oleh Kasir.")
        if tgl_bayar < date.fromisoformat(akad[0]["TglGadai"]):
            raise ValueError("Tanggal bayar tidak boleh sebelum tanggal gadai.")
        terakhir = self.query("SELECT MAX(TglBayar) FROM PEMBAYARAN_ANGSURAN WHERE NoPerjanjian = ?", (no,))[0][0]
        if terakhir and tgl_bayar < date.fromisoformat(terakhir):      # perbaikan hasil uji Tahap 7
            raise ValueError("Tanggal bayar tidak boleh sebelum pembayaran terakhir "
                             f"({tanggal_panjang(terakhir)}).")
        if min(pokok, sewa, denda) < 0:
            raise ValueError("Nominal pembayaran tidak boleh negatif.")
        if pokok + sewa + denda <= 0:
            raise ValueError("Total pembayaran harus lebih dari 0.")
        sisa = self.sisa_pokok(no)
        if pokok > sisa:
            raise ValueError(f"Angsuran pokok melebihi sisa pinjaman ({rupiah(sisa)}).")
        with self.transaksi():
            kw = self.id_baru("PEMBAYARAN_ANGSURAN", "NoKwitansi", "KW", 3)
            self.jalankan("INSERT INTO PEMBAYARAN_ANGSURAN VALUES (?,?,?,?,?,?,?)",
                              (kw, tgl_bayar.isoformat(), pokok, sewa, denda, no, id_pegawai))
            if pokok == sisa:        # pokok habis -> status akad otomatis Lunas
                self.jalankan("UPDATE PERJANJIAN_GADAI SET StatusAkad = ? WHERE NoPerjanjian = ?",
                                  (STATUS_LUNAS, no))
        return kw


    def ubah_nasabah(self, idn, nama, ktp, hp, alamat):
        if not nama.strip() or not ktp.strip():
            raise ValueError("Nama dan No. KTP wajib diisi.")
        if not ktp.strip().isdigit():
            raise ValueError("No. KTP hanya boleh berisi angka.")
        if self.query("SELECT 1 FROM NASABAH WHERE NoKTP = ? AND IDNasabah <> ?", (ktp.strip(), idn)):
            raise ValueError("No. KTP sudah dipakai nasabah lain.")
        with self.transaksi():
            self.jalankan("UPDATE NASABAH SET NamaNasabah = ?, NoKTP = ?, NoHP = ?, Alamat = ? "
                              "WHERE IDNasabah = ?", (nama.strip(), ktp.strip(), hp.strip(), alamat.strip(), idn))

    def ubah_kategori(self, idk, nama, tarif):
        if not nama.strip():
            raise ValueError("Nama kategori wajib diisi.")
        if tarif < 0:
            raise ValueError("Tarif sewa modal tidak boleh negatif.")
        with self.transaksi():
            self.jalankan("UPDATE KATEGORI_BARANG SET NamaKategori = ?, TarifSewaModalPerHari = ? "
                              "WHERE IDKategori = ?", (nama.strip(), tarif, idk))

    # ---- data untuk tampilan ----
    def daftar_akad(self, kata="", status="Semua"):
        """Daftar perjanjian + sisa pokok + keterangan jatuh tempo, bisa dicari/disaring."""
        hari_ini = date.today()
        hasil = []
        for r in self.query(
                "SELECT p.*, n.NamaNasabah, g.NamaPegawai, s.status_akad_info FROM PERJANJIAN_GADAI p "
                "JOIN NASABAH n ON n.IDNasabah = p.IDNasabah JOIN PEGAWAI g ON g.IDPegawai = p.IDPegawai "
                "JOIN STATUS_AKAD s ON s.StatusAkad = p.StatusAkad ORDER BY p.NoPerjanjian DESC"):
            a = dict(r)
            a["Sisa"] = self.sisa_pokok(a["NoPerjanjian"])
            a["SelisihHari"] = (date.fromisoformat(a["TglJatuhTempo"]) - hari_ini).days
            if a["StatusAkad"] == STATUS_LUNAS:
                a["Label"], a["Keterangan"] = "Lunas", "Selesai"
            elif a["SelisihHari"] < 0:
                a["Label"], a["Keterangan"] = "Lewat Jatuh Tempo", f"Terlambat {-a['SelisihHari']} hari"
            else:
                a["Label"] = "Aktif"
                a["Keterangan"] = "Jatuh tempo hari ini" if a["SelisihHari"] == 0 \
                    else f"{a['SelisihHari']} hari lagi"
            if status != "Semua" and a["Label"] != status:
                continue
            if kata.strip() and kata.strip().lower() not in \
                    f"{a['NoPerjanjian']} {a['NamaNasabah']} {a['IDNasabah']}".lower():
                continue
            hasil.append(a)
        return hasil

    def ringkasan(self):
        akad = self.daftar_akad()
        berjalan = [a for a in akad if a["StatusAkad"] == STATUS_AKTIF]
        masuk = self.query("SELECT COALESCE(SUM(SewaModalDibayar), 0), COALESCE(SUM(DendaAdmin), 0) "
                           "FROM PEMBAYARAN_ANGSURAN")[0]
        return {
            "aktif": len(berjalan),
            "beredar": sum(a["Sisa"] for a in berjalan),
            "telat": sum(1 for a in berjalan if a["SelisihHari"] < 0),
            "sewa": masuk[0], "denda": masuk[1],
            "nasabah": self.query("SELECT COUNT(*) FROM NASABAH")[0][0],
            "barang": sum(self.query("SELECT COUNT(*) FROM DETAIL_GADAI WHERE NoPerjanjian = ?",
                                     (a["NoPerjanjian"],))[0][0] for a in berjalan),
        }

    def barang_akad(self, no):
        return self.query(
            "SELECT b.IDBarang, b.NamaBarang, k.NamaKategori, k.TarifSewaModalPerHari, b.NilaiTaksiran, "
            "d.NilaiPinjamanBarang FROM DETAIL_GADAI d JOIN BARANG_JAMINAN b ON b.IDBarang = d.IDBarang "
            "JOIN KATEGORI_BARANG k ON k.IDKategori = b.IDKategori WHERE d.NoPerjanjian = ? "
            "ORDER BY b.IDBarang", (no,))

    def riwayat_bayar(self, no):
        return self.query(
            "SELECT a.NoKwitansi, a.TglBayar, a.AngsuranPokok, a.SewaModalDibayar, a.DendaAdmin, "
            "g.NamaPegawai FROM PEMBAYARAN_ANGSURAN a JOIN PEGAWAI g ON g.IDPegawai = a.IDPegawai "
            "WHERE a.NoPerjanjian = ? ORDER BY a.TglBayar, a.NoKwitansi", (no,))

    # ---- dokumen cetak ----
    def teks_sbg(self, no):
        """Surat Bukti Gadai (SBG) dalam bentuk teks siap cetak."""
        a = [x for x in self.daftar_akad() if x["NoPerjanjian"] == no][0]
        n = self.query("SELECT * FROM NASABAH WHERE IDNasabah = ?", (a["IDNasabah"],))[0]
        g = "=" * LEBAR_DOKUMEN
        t = [g, NAMA_UNIT.center(LEBAR_DOKUMEN), "SURAT BUKTI GADAI (SBG)".center(LEBAR_DOKUMEN), g,
             f"No. Perjanjian : {no}",
             f"Tanggal Gadai  : {tanggal_panjang(a['TglGadai'])}",
             f"Jatuh Tempo    : {tanggal_panjang(a['TglJatuhTempo'])}",
             f"Status Akad    : {a['Label']}", "",
             "NASABAH",
             f"  ID / Nama    : {n['IDNasabah'].strip()} / {n['NamaNasabah']}",
             f"  No. KTP      : {n['NoKTP']}",
             f"  No. HP       : {n['NoHP']}",
             f"  Alamat       : {n['Alamat']}", "",
             "BARANG JAMINAN", "-" * LEBAR_DOKUMEN]
        per_hari = 0
        for i, b in enumerate(self.barang_akad(no), 1):
            per_hari += b["TarifSewaModalPerHari"] * b["NilaiTaksiran"] / SATUAN_TAKSIRAN
            t += [f"{i}. {b['NamaBarang']} ({b['IDBarang']}) - {b['NamaKategori']}",
                  f"   Taksiran {rupiah(b['NilaiTaksiran']):>18}   Pinjaman {rupiah(b['NilaiPinjamanBarang']):>18}"]
        t += ["-" * LEBAR_DOKUMEN,
              f"TOTAL PINJAMAN              : {rupiah(a['TotalPinjaman']):>18}",
              f"Sewa modal per hari         : {rupiah(per_hari):>18}",
              f"Sisa pokok saat ini         : {rupiah(a['Sisa']):>18}", "",
              "Sewa modal dihitung per hari sesuai tarif kategori",
              "barang dan nilai taksirannya, dan dibayar saat",
              "angsuran atau pelunasan.", "",
              f"{'Nasabah,':<30}{'Penaksir,'}", "", "",
              f"{'(' + n['NamaNasabah'] + ')':<30}({a['NamaPegawai']})", g]
        return "\n".join(t)

    def teks_kwitansi(self, kw):
        p = self.query(
            "SELECT a.*, g.NamaPegawai, n.NamaNasabah, n.IDNasabah AS IDN FROM PEMBAYARAN_ANGSURAN a "
            "JOIN PEGAWAI g ON g.IDPegawai = a.IDPegawai "
            "JOIN PERJANJIAN_GADAI j ON j.NoPerjanjian = a.NoPerjanjian "
            "JOIN NASABAH n ON n.IDNasabah = j.IDNasabah WHERE a.NoKwitansi = ?", (kw,))[0]
        total = p["AngsuranPokok"] + p["SewaModalDibayar"] + p["DendaAdmin"]
        sisa = self.query(
            "SELECT j.TotalPinjaman - COALESCE(SUM(a.AngsuranPokok), 0) FROM PERJANJIAN_GADAI j "
            "LEFT JOIN PEMBAYARAN_ANGSURAN a ON a.NoPerjanjian = j.NoPerjanjian "
            "AND (a.TglBayar < ? OR (a.TglBayar = ? AND a.NoKwitansi <= ?)) "
            "WHERE j.NoPerjanjian = ?", (p["TglBayar"], p["TglBayar"], kw, p["NoPerjanjian"]))[0][0]
        g = "=" * LEBAR_DOKUMEN
        t = [g, NAMA_UNIT.center(LEBAR_DOKUMEN), "KWITANSI PEMBAYARAN".center(LEBAR_DOKUMEN), g,
             f"No. Kwitansi   : {kw}",
             f"Tanggal Bayar  : {tanggal_panjang(p['TglBayar'])}",
             f"No. Perjanjian : {p['NoPerjanjian']}",
             f"Nasabah        : {p['IDN'].strip()} / {p['NamaNasabah']}",
             "-" * LEBAR_DOKUMEN,
             f"Angsuran pokok       : {rupiah(p['AngsuranPokok']):>20}",
             f"Sewa modal           : {rupiah(p['SewaModalDibayar']):>20}",
             f"Denda administrasi   : {rupiah(p['DendaAdmin']):>20}",
             "-" * LEBAR_DOKUMEN,
             f"TOTAL DIBAYAR        : {rupiah(total):>20}",
             f"Sisa pokok pinjaman  : {rupiah(sisa):>20}"]
        if sisa <= 0:
            t += ["", "*** LUNAS - barang jaminan dapat diambil ***".center(LEBAR_DOKUMEN)]
        t += ["", f"{'':<30}Kasir,", "", "", f"{'':<30}({p['NamaPegawai']})", g]
        return "\n".join(t)


# ---------------------------------------------------------------------------
# 3. FUNGSI BANTU
# ---------------------------------------------------------------------------
def rupiah(nilai):
    return "Rp " + f"{nilai:,.0f}".replace(",", ".")


def rupiah_ringkas(nilai):
    """Bentuk ringkas untuk tampilan sempit: Rp 104,5 juta / Rp 1,2 miliar."""
    for batas, nama in ((1e9, "miliar"), (1e6, "juta"), (1e3, "ribu")):
        if nilai >= batas:
            angka = f"{nilai / batas:,.1f}".replace(",", "#").replace(".", ",").replace("#", ".")
            return f"Rp {angka.removesuffix(',0')} {nama}"
    return rupiah(nilai)


def baca_angka(teks, nama_kolom):
    bersih = teks.strip().replace("Rp", "").replace(".", "").replace(",", "").replace(" ", "")
    if not bersih.isdigit():
        raise ValueError(f"{nama_kolom} harus berupa angka, contoh: 5000000")
    return float(bersih)


def baca_tanggal(teks, nama_kolom):
    try:
        return datetime.strptime(teks.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{nama_kolom} harus berformat TTTT-BB-HH, contoh: 2026-11-11")


BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
         "September", "Oktober", "November", "Desember"]


def tanggal_panjang(iso):
    t = date.fromisoformat(iso) if isinstance(iso, str) else iso
    return f"{t.day} {BULAN[t.month - 1]} {t.year}"


# ---------------------------------------------------------------------------
# 4. TAMPILAN (GUI TKINTER)
# ---------------------------------------------------------------------------
W = {  # palet warna
    "hijau": "#0B6B4F", "hijau_tua": "#07503B", "hijau_gelap": "#053629", "hijau_muda": "#E7F3EE",
    "emas": "#C9A227", "latar": "#F2F5F4", "kartu": "#FFFFFF", "garis": "#DCE3E0",
    "teks": "#1D2926", "abu": "#66736F", "merah": "#B3261E", "merah_muda": "#FCE9E7",
    "biru": "#1F5FA8", "zebra": "#F7FAF9",
}

MENU = [("dasbor", "Dasbor"), ("akad", "Perjanjian Gadai"), ("bayar", "Pembayaran"),
        ("nasabah", "Nasabah"), ("barang", "Barang Jaminan"), ("kategori", "Kategori & Tarif"),
        ("pegawai", "Pegawai")]


class Aplikasi(tk.Tk):
    def __init__(self):
        super().__init__()
        self.db = None
        self.petugas = None            # pegawai yang sedang masuk
        self.halaman = "dasbor"
        self.akad_terpilih = None
        self.title(f"{NAMA_APLIKASI} - {NAMA_UNIT}")
        self.geometry("1220x740")
        self.minsize(1100, 680)
        self.configure(bg=W["latar"])
        self.cari_akad = tk.StringVar()
        self.saring_akad = tk.StringVar(value="Semua")
        self.cari_bayar = tk.StringVar()
        self.cari_nasabah = tk.StringVar()
        self.atur_gaya()
        self.hubungkan(muat_koneksi())

    # ------------------------------------------------------------------ gaya
    def atur_gaya(self):
        keluarga = "Segoe UI" if "Segoe UI" in tkfont.families() else \
            "Helvetica Neue" if "Helvetica Neue" in tkfont.families() else "DejaVu Sans"
        mono = "Consolas" if "Consolas" in tkfont.families() else "Courier New" \
            if "Courier New" in tkfont.families() else "DejaVu Sans Mono"
        self.f = {
            "biasa": (keluarga, 10), "tebal": (keluarga, 10, "bold"), "kecil": (keluarga, 9),
            "judul": (keluarga, 17, "bold"), "sub": (keluarga, 12, "bold"),
            "angka": (keluarga, 18, "bold"), "merek": (keluarga, 22, "bold"), "mono": (mono, 10),
        }
        self.option_add("*Font", self.f["biasa"])
        self.option_add("*TCombobox*Listbox.font", self.f["biasa"])
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", font=self.f["biasa"], background=W["kartu"], foreground=W["teks"])
        s.configure("Treeview", rowheight=30, background=W["kartu"], fieldbackground=W["kartu"],
                    bordercolor=W["garis"], lightcolor=W["kartu"], darkcolor=W["kartu"])
        s.configure("Treeview.Heading", font=self.f["tebal"], background=W["hijau_muda"],
                    foreground=W["hijau_tua"], relief="flat", padding=(8, 7))
        s.map("Treeview.Heading", background=[("active", W["hijau_muda"])])
        s.map("Treeview", background=[("selected", W["hijau"])], foreground=[("selected", "#FFFFFF")])
        s.configure("Utama.TButton", font=self.f["tebal"], background=W["hijau"], foreground="#FFFFFF",
                    padding=(16, 8), borderwidth=0, focuscolor=W["hijau"])
        s.map("Utama.TButton", background=[("active", W["hijau_tua"]), ("pressed", W["hijau_gelap"])])
        s.configure("Biasa.TButton", background=W["kartu"], foreground=W["teks"], padding=(14, 7),
                    bordercolor=W["garis"], lightcolor=W["kartu"], darkcolor=W["kartu"],
                    focuscolor=W["kartu"])
        s.map("Biasa.TButton", background=[("active", W["hijau_muda"])])
        s.configure("Bahaya.TButton", background=W["kartu"], foreground=W["merah"], padding=(14, 7),
                    bordercolor=W["garis"], lightcolor=W["kartu"], darkcolor=W["kartu"],
                    focuscolor=W["kartu"])
        s.map("Bahaya.TButton", background=[("active", W["merah_muda"])])
        s.configure("TEntry", padding=6, bordercolor=W["garis"], lightcolor=W["kartu"],
                    darkcolor=W["kartu"], fieldbackground="#FFFFFF")
        s.configure("TCombobox", padding=5, bordercolor=W["garis"], lightcolor=W["kartu"],
                    darkcolor=W["kartu"], arrowcolor=W["hijau"])
        s.map("TCombobox", fieldbackground=[("readonly", "#FFFFFF")],
              selectbackground=[("readonly", "#FFFFFF")], selectforeground=[("readonly", W["teks"])])
        s.configure("Vertical.TScrollbar", background=W["latar"], troughcolor=W["kartu"],
                    bordercolor=W["kartu"], arrowcolor=W["abu"])

    # ------------------------------------------------------- komponen kecil
    def teks(self, induk, isi, gaya="biasa", warna="teks", bg=None, **kw):
        return tk.Label(induk, text=isi, font=self.f[gaya], fg=W.get(warna, warna),
                        bg=bg or induk["bg"], **kw)

    def kartu(self, induk, **kw):
        return tk.Frame(induk, bg=W["kartu"], highlightthickness=1,
                        highlightbackground=W["garis"], **kw)

    def tombol(self, induk, isi, perintah, gaya="Utama"):
        return ttk.Button(induk, text=isi, command=perintah, style=f"{gaya}.TButton", cursor="hand2")

    def tabel(self, induk, kolom, tinggi=8):
        """kolom = daftar (judul, lebar, rata). Mengembalikan (bingkai, treeview)."""
        bingkai = tk.Frame(induk, bg=W["kartu"])
        tv = ttk.Treeview(bingkai, columns=[k[0] for k in kolom], show="headings",
                          height=tinggi, selectmode="browse")
        for judul, lebar, rata in kolom:
            tv.heading(judul, text=judul, anchor=rata)
            tv.column(judul, width=lebar, minwidth=40, anchor=rata)
        gulung = ttk.Scrollbar(bingkai, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=gulung.set)
        tv.pack(side="left", fill="both", expand=True)
        gulung.pack(side="right", fill="y")
        dasar = sum(k[1] for k in kolom)
        huruf_judul = tkfont.Font(font=self.f["tebal"])
        minimum = [huruf_judul.measure(judul) + 28 for judul, _, _ in kolom]

        def paskan(e):
            """Bagi lebar tabel sesuai proporsi kolom, tetapi tiap kolom minimal selebar judulnya
            (agar judul tidak terpotong pada layar dengan skala tampilan besar)."""
            tersedia = e.width - 4
            lebar = [max(tersedia * k[1] / dasar, m) for k, m in zip(kolom, minimum)]
            lebih = sum(lebar) - tersedia
            if lebih > 0:       # kurangi kolom yang masih di atas minimumnya
                ruang = [w - m for w, m in zip(lebar, minimum)]
                total_ruang = sum(ruang)
                if total_ruang > 0:
                    lebar = [w - lebih * r / total_ruang if lebih < total_ruang else m
                             for w, r, m in zip(lebar, ruang, minimum)]
            for (judul, _, _), w in zip(kolom, lebar):
                tv.column(judul, width=int(w))
        tv.bind("<Configure>", paskan)
        tv.tag_configure("zebra", background=W["zebra"])
        tv.tag_configure("telat", foreground=W["merah"])
        tv.tag_configure("lunas", foreground=W["abu"])
        return bingkai, tv

    def isi_tabel(self, tv, baris, tag=None):
        tv.delete(*tv.get_children())
        for i, b in enumerate(baris):
            tags = (["zebra"] if i % 2 else []) + ([tag[i]] if tag and tag[i] else [])
            tv.insert("", "end", values=[str(x) for x in b], tags=tags)

    @staticmethod
    def terpilih(tv):
        pilih = tv.selection()
        return tv.item(pilih[0], "values") if pilih else None

    def coba(self, aksi, induk=None):
        """Menjalankan aksi. Kesalahan input ditampilkan sebagai pesan; True jika berhasil."""
        try:
            aksi()
            return True
        except (ValueError, mysql.connector.Error) as e:
            if isinstance(e, mysql.connector.Error):
                e = pesan_galat(e)
            messagebox.showerror("Tidak dapat diproses", str(e), parent=induk or self)
            return False

    def dialog(self, judul, keterangan=""):
        """Jendela dialog bergaya seragam. Mengembalikan (jendela, badan)."""
        d = tk.Toplevel(self)
        d.title(judul)
        d.configure(bg=W["kartu"])
        d.transient(self)
        d.resizable(False, False)
        kepala = tk.Frame(d, bg=W["hijau"])
        kepala.pack(fill="x")
        self.teks(kepala, judul, "sub", "#FFFFFF").pack(anchor="w", padx=20, pady=(14, 0 if keterangan else 14))
        if keterangan:
            self.teks(kepala, keterangan, "kecil", "#CFE6DD").pack(anchor="w", padx=20, pady=(2, 12))
        badan = tk.Frame(d, bg=W["kartu"])
        badan.pack(fill="both", expand=True, padx=20, pady=16)
        d.after(10, lambda: self.tengahkan(d))
        d.grab_set()
        return d, badan

    def tengahkan(self, d):
        d.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - d.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - d.winfo_height()) // 3
        d.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def isian(self, induk, baris, label, nilai="", pilihan=None, lebar=32, kolom=0):
        """Satu baris formulir: label + kotak isian (atau daftar pilihan)."""
        self.teks(induk, label, "kecil", "abu").grid(row=baris * 2, column=kolom, sticky="w",
                                                     padx=(0, 16), pady=(6, 2))
        if pilihan is not None:
            k = ttk.Combobox(induk, values=pilihan, state="readonly", width=lebar - 2)
            if nilai in pilihan:
                k.set(nilai)
            elif pilihan:
                k.current(0)
        else:
            k = ttk.Entry(induk, width=lebar)
            k.insert(0, nilai)
        k.grid(row=baris * 2 + 1, column=kolom, sticky="we", padx=(0, 16))
        return k

    def dokumen(self, judul, isi, nama_file):
        """Menampilkan dokumen cetak (SBG / kwitansi) dan menyimpannya ke file teks."""
        d, badan = self.dialog(judul, "Pratinjau dokumen - simpan ke file untuk dicetak")
        kertas = tk.Text(badan, font=self.f["mono"], width=LEBAR_DOKUMEN + 4, height=min(isi.count("\n") + 2, 28),
                         bg="#FFFEF8", fg=W["teks"], relief="flat", padx=14, pady=12,
                         highlightthickness=1, highlightbackground=W["garis"])
        kertas.insert("1.0", isi)
        kertas.configure(state="disabled")
        gulung = ttk.Scrollbar(badan, orient="vertical", command=kertas.yview)
        kertas.configure(yscrollcommand=gulung.set)
        bawah = tk.Frame(badan, bg=W["kartu"])
        bawah.pack(side="bottom", fill="x", pady=(14, 0))
        kertas.pack(side="left")
        gulung.pack(side="left", fill="y")

        def simpan():
            path = filedialog.asksaveasfilename(parent=d, defaultextension=".txt", initialfile=nama_file,
                                                filetypes=[("Berkas teks", "*.txt")])
            if path:
                with open(path, "w", encoding="utf-8") as berkas:
                    berkas.write(isi + "\n")
                messagebox.showinfo("Tersimpan", f"Dokumen disimpan di:\n{path}", parent=d)

        self.tombol(bawah, "Simpan ke File", simpan).pack(side="right")
        self.tombol(bawah, "Tutup", d.destroy, "Biasa").pack(side="right", padx=8)

    # ---------------------------------------------------------- layar masuk
    def bersihkan(self):
        for w in self.winfo_children():
            w.destroy()

    def layar_depan(self):
        """Kerangka layar pembuka: panel merek di kiri, kartu kosong di kanan."""
        self.bersihkan()
        self.petugas = None
        kiri = tk.Frame(self, bg=W["hijau"], width=480)
        kiri.pack(side="left", fill="y")
        kiri.pack_propagate(False)
        tengah = tk.Frame(kiri, bg=W["hijau"])
        tengah.place(relx=0.5, rely=0.45, anchor="center")
        tk.Frame(tengah, bg=W["emas"], height=4, width=56).pack(anchor="w", pady=(0, 18))
        self.teks(tengah, NAMA_APLIKASI, "merek", "#FFFFFF").pack(anchor="w")
        self.teks(tengah, NAMA_UNIT, "sub", "#CFE6DD").pack(anchor="w", pady=(4, 22))
        for baris in ("Pinjaman tunai dengan jaminan barang bergerak",
                      "Sewa modal dihitung per hari per kategori barang",
                      "Penaksiran, akad, angsuran, dan pelunasan"):
            self.teks(tengah, "•  " + baris, "biasa", "#E3F1EC").pack(anchor="w", pady=3)

        kanan = tk.Frame(self, bg=W["latar"])
        kanan.pack(side="left", fill="both", expand=True)
        kotak = self.kartu(kanan)
        kotak.place(relx=0.5, rely=0.45, anchor="center")
        isi = tk.Frame(kotak, bg=W["kartu"])
        isi.pack(padx=36, pady=32)
        return isi

    def hubungkan(self, cfg, simpan=False):
        """Mencoba menyambung ke MySQL. Gagal -> layar koneksi; berhasil -> layar masuk."""
        try:
            self.db = Database(cfg)
        except (mysql.connector.Error, ValueError) as e:
            self.db = None
            self.layar_koneksi(cfg, pesan_galat(e) if isinstance(e, mysql.connector.Error) else str(e))
            return
        if simpan:
            simpan_koneksi(cfg)
        self.layar_masuk()

    def layar_koneksi(self, cfg, pesan=""):
        isi = self.layar_depan()
        self.teks(isi, "Hubungkan ke MySQL", "judul").pack(anchor="w")
        self.teks(isi, "Isi sama seperti koneksi di MySQL Workbench.", "biasa", "abu").pack(anchor="w", pady=(4, 6))
        if pesan:
            self.teks(isi, pesan, "kecil", "merah", justify="left", wraplength=330).pack(anchor="w", pady=(0, 6))
        form = tk.Frame(isi, bg=W["kartu"])
        form.pack(fill="x")
        e_host = self.isian(form, 0, "Host", cfg["host"], lebar=26, kolom=0)
        e_port = self.isian(form, 0, "Port", str(cfg["port"]), lebar=12, kolom=1)
        e_user = self.isian(form, 1, "User", cfg["user"], lebar=26, kolom=0)
        e_db = self.isian(form, 1, "Database", cfg["database"], lebar=12, kolom=1)
        self.teks(isi, "Password", "kecil", "abu").pack(anchor="w", pady=(6, 2))
        e_pass = ttk.Entry(isi, show="\u2022")
        e_pass.insert(0, cfg["password"])
        e_pass.pack(fill="x", padx=(0, 16))
        e_pass.focus_set()

        def sambung(_=None):
            if not e_port.get().strip().isdigit():
                messagebox.showerror("Port tidak valid", "Port harus berupa angka, biasanya 3306.")
                return
            self.unbind("<Return>")
            self.hubungkan({"host": e_host.get().strip(), "port": int(e_port.get()), "user": e_user.get().strip(),
                            "password": e_pass.get(), "database": e_db.get().strip()}, simpan=True)

        b = self.tombol(isi, "Hubungkan", sambung)
        b.pack(fill="x", pady=(18, 0), padx=(0, 16))
        self.bind("<Return>", sambung)
        self.teks(isi, "Database dan tabel dibuat otomatis bila belum ada.\n"
                       "Pengaturan ini disimpan di koneksi_mysql.json.",
                  "kecil", "abu", justify="left").pack(anchor="w", pady=(16, 0))

    def layar_masuk(self):
        isi = self.layar_depan()
        self.teks(isi, "Masuk Petugas", "judul").pack(anchor="w")
        self.teks(isi, "Pilih nama Anda untuk mulai melayani nasabah.", "biasa", "abu").pack(anchor="w", pady=(4, 18))
        daftar = [f"{r[0]}  -  {r[1]}  ({r[2]})" for r in self.db.query(
            "SELECT g.IDPegawai, g.NamaPegawai, r.role_pegawai_info FROM PEGAWAI g "
            "JOIN ROLE_PEGAWAI r ON r.RolePegawai = g.RolePegawai ORDER BY g.IDPegawai")]
        self.teks(isi, "Petugas", "kecil", "abu").pack(anchor="w")
        pilih = ttk.Combobox(isi, values=daftar, state="readonly", width=38)
        if daftar:
            pilih.current(0)
        pilih.pack(pady=(2, 18), ipady=3)

        def masuk(_=None):
            if not pilih.get():
                messagebox.showerror("Belum ada pegawai", "Data pegawai kosong.")
                return
            r = self.db.query("SELECT g.*, r.role_pegawai_info FROM PEGAWAI g JOIN ROLE_PEGAWAI r "
                              "ON r.RolePegawai = g.RolePegawai WHERE g.IDPegawai = ?",
                              (pilih.get().split("  -  ")[0],))[0]
            self.petugas = dict(r)
            self.layar_utama()

        b = self.tombol(isi, "Masuk", masuk)
        b.pack(fill="x")
        self.bind("<Return>", masuk)
        self.teks(isi, "Penaksir: membuat akad gadai\nKasir: menerima pembayaran",
                  "kecil", "abu", justify="left").pack(anchor="w", pady=(18, 0))
        bawah = tk.Frame(isi, bg=W["kartu"])
        bawah.pack(fill="x", pady=(14, 0))
        self.teks(bawah, f"MySQL: {self.db.nama}", "kecil", "abu").pack(side="left")
        ubah = tk.Label(bawah, text="Ubah koneksi", font=self.f["kecil"], fg=W["hijau"], bg=W["kartu"],
                        cursor="hand2")
        ubah.pack(side="right")
        ubah.bind("<Button-1>", lambda e: (self.unbind("<Return>"), self.layar_koneksi(muat_koneksi())))

    # ---------------------------------------------------------- layar utama
    def layar_utama(self):
        self.bersihkan()
        self.unbind("<Return>")
        sisi = tk.Frame(self, bg=W["hijau_tua"], width=230)
        sisi.pack(side="left", fill="y")
        sisi.pack_propagate(False)
        merek = tk.Frame(sisi, bg=W["hijau_tua"])
        merek.pack(fill="x", padx=20, pady=(22, 18))
        self.teks(merek, NAMA_APLIKASI, "sub", "#FFFFFF").pack(anchor="w")
        self.teks(merek, "Layanan Gadai", "kecil", "#A9CFC2").pack(anchor="w")
        tk.Frame(sisi, bg=W["hijau"], height=1).pack(fill="x", padx=20, pady=(0, 10))

        self.nav = {}
        for kunci, label in MENU:
            baris = tk.Frame(sisi, bg=W["hijau_tua"], cursor="hand2")
            baris.pack(fill="x")
            garis = tk.Frame(baris, bg=W["hijau_tua"], width=4)
            garis.pack(side="left", fill="y")
            lbl = tk.Label(baris, text=label, font=self.f["biasa"], fg="#D5E9E2", bg=W["hijau_tua"],
                           anchor="w", padx=18, pady=10)
            lbl.pack(side="left", fill="x", expand=True)
            for w in (baris, lbl):
                w.bind("<Button-1>", lambda e, k=kunci: self.buka(k))
            self.nav[kunci] = (baris, garis, lbl)

        kaki = tk.Frame(sisi, bg=W["hijau_gelap"])
        kaki.pack(side="bottom", fill="x")
        self.teks(kaki, self.petugas["NamaPegawai"], "tebal", "#FFFFFF").pack(anchor="w", padx=20, pady=(14, 0))
        self.teks(kaki, f"{self.petugas['IDPegawai']} • {self.petugas['role_pegawai_info']}",
                  "kecil", "#A9CFC2").pack(anchor="w", padx=20)
        ganti = tk.Label(kaki, text="Ganti Petugas / Keluar", font=self.f["kecil"], fg=W["emas"],
                         bg=W["hijau_gelap"], cursor="hand2")
        ganti.pack(anchor="w", padx=20, pady=(8, 14))
        ganti.bind("<Button-1>", lambda e: self.layar_masuk())

        kanan = tk.Frame(self, bg=W["latar"])
        kanan.pack(side="left", fill="both", expand=True)
        kepala = tk.Frame(kanan, bg=W["kartu"], highlightthickness=1, highlightbackground=W["garis"])
        kepala.pack(fill="x")
        self.judul = self.teks(kepala, "", "judul")
        self.judul.pack(side="left", padx=24, pady=14)
        self.teks(kepala, tanggal_panjang(date.today()), "biasa", "abu").pack(side="right", padx=24)
        self.isi = tk.Frame(kanan, bg=W["latar"])
        self.isi.pack(fill="both", expand=True, padx=24, pady=18)
        self.buka("dasbor")

    def buka(self, kunci):
        """Pindah halaman: isi lama dibuang lalu halaman dibangun ulang dari data terbaru."""
        self.halaman = kunci
        for k, (baris, garis, lbl) in self.nav.items():
            aktif = k == kunci
            bg = W["hijau"] if aktif else W["hijau_tua"]
            baris.configure(bg=bg)
            garis.configure(bg=W["emas"] if aktif else W["hijau_tua"])
            lbl.configure(bg=bg, fg="#FFFFFF" if aktif else "#D5E9E2",
                          font=self.f["tebal" if aktif else "biasa"])
        self.judul.configure(text=dict(MENU)[kunci])
        for w in self.isi.winfo_children():
            w.destroy()
        getattr(self, "hal_" + kunci)(self.isi)

    def segarkan(self):
        self.buka(self.halaman)

    def bilah(self, induk):
        b = tk.Frame(induk, bg=W["latar"])
        b.pack(fill="x", pady=(0, 12))
        return b

    def kotak_cari(self, induk, variabel, muat, lebar=30):
        self.teks(induk, "Cari", "kecil", "abu").pack(side="left", padx=(0, 8))
        e = ttk.Entry(induk, textvariable=variabel, width=lebar)
        e.pack(side="left")
        e.bind("<KeyRelease>", lambda _: muat())
        return e

    # --------------------------------------------------------------- dasbor
    def muatkan_angka(self, label, lebar):
        """Kecilkan huruf angka kartu dasbor sampai muat di lebar kartu. Bila angka lengkap tetap
        tidak muat pada ukuran 13, tampilkan bentuk ringkasnya (mis. Rp 104,5 juta)."""
        if lebar <= 1:
            return
        f = label._huruf
        for teks, batas in ((label._lengkap, 13), (label._ringkas, 10)):
            ukuran = self.f["angka"][1]
            f.configure(size=ukuran)
            while f.measure(teks) > lebar and ukuran > batas:
                ukuran -= 1
                f.configure(size=ukuran)
            if f.measure(teks) <= lebar:
                break
        label.configure(text=teks, font=f)

    def hal_dasbor(self, induk):
        r = self.db.ringkasan()
        deret = tk.Frame(induk, bg=W["latar"])
        deret.pack(fill="x")
        data = [("Akad Aktif", str(r["aktif"]), f"{r['barang']} barang dijaminkan", "hijau"),
                ("Pinjaman Beredar", rupiah(r["beredar"]), "sisa pokok akad aktif", "biru"),
                ("Lewat Jatuh Tempo", str(r["telat"]), "akad perlu ditagih", "merah"),
                ("Sewa Modal Diterima", rupiah(r["sewa"]), f"denda admin {rupiah(r['denda'])}", "emas"),
                ("Nasabah Terdaftar", str(r["nasabah"]), "pemilik barang jaminan", "hijau")]
        ringkas = {"Pinjaman Beredar": rupiah_ringkas(r["beredar"]),
                   "Sewa Modal Diterima": rupiah_ringkas(r["sewa"])}
        for i, (judul, nilai, catatan, warna) in enumerate(data):
            k = self.kartu(deret)
            k.grid(row=0, column=i, sticky="nsew", padx=(0, 0 if i == len(data) - 1 else 12))
            deret.columnconfigure(i, weight=1, uniform="kartu")
            tk.Frame(k, bg=W[warna], height=4).pack(fill="x")
            self.teks(k, judul, "kecil", "abu", W["kartu"]).pack(anchor="w", padx=16, pady=(12, 0))
            angka = tk.Label(k, text=nilai, bg=W["kartu"],
                             fg=W["merah" if warna == "merah" and r["telat"] else "teks"])
            angka._huruf = tkfont.Font(font=self.f["angka"])
            angka._lengkap, angka._ringkas = nilai, ringkas.get(judul, nilai)
            angka.configure(font=angka._huruf)
            angka.pack(anchor="w", padx=16)
            k.bind("<Configure>", lambda e, lbl=angka: self.muatkan_angka(lbl, e.width - 32))
            self.teks(k, catatan, "kecil", "abu", W["kartu"]).pack(anchor="w", padx=16, pady=(0, 12))

        bawah = tk.Frame(induk, bg=W["latar"])
        bawah.pack(fill="both", expand=True, pady=(16, 0))
        bawah.columnconfigure(0, weight=3, uniform="p")
        bawah.columnconfigure(1, weight=2, uniform="p")
        bawah.rowconfigure(0, weight=1)

        k1 = self.kartu(bawah)
        k1.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.teks(k1, "Perlu Perhatian", "sub").pack(anchor="w", padx=16, pady=(14, 0))
        self.teks(k1, "Akad terlambat atau jatuh tempo dalam 7 hari. Klik dua kali untuk membuka.",
                  "kecil", "abu").pack(anchor="w", padx=16, pady=(0, 10))
        b1, t1 = self.tabel(k1, [("No. Akad", 80, "w"), ("Nasabah", 150, "w"), ("Jatuh Tempo", 95, "w"),
                                  ("Sisa Pokok", 120, "e"), ("Keterangan", 140, "w")], 9)
        b1.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        perlu = sorted((a for a in self.db.daftar_akad() if a["StatusAkad"] == STATUS_AKTIF
                        and a["SelisihHari"] <= 7), key=lambda a: a["SelisihHari"])
        self.isi_tabel(t1, [(a["NoPerjanjian"], a["NamaNasabah"], a["TglJatuhTempo"], rupiah(a["Sisa"]),
                             a["Keterangan"]) for a in perlu],
                       ["telat" if a["SelisihHari"] < 0 else "" for a in perlu])

        def ke_akad(_):
            pilih = self.terpilih(t1)
            if pilih:
                self.akad_terpilih = pilih[0]
                self.cari_akad.set("")
                self.saring_akad.set("Semua")
                self.buka("akad")
        t1.bind("<Double-1>", ke_akad)

        k2 = self.kartu(bawah)
        k2.grid(row=0, column=1, sticky="nsew")
        self.teks(k2, "Pembayaran Terakhir", "sub").pack(anchor="w", padx=16, pady=(14, 0))
        self.teks(k2, "Enam kwitansi terbaru.", "kecil", "abu").pack(anchor="w", padx=16, pady=(0, 10))
        b2, t2 = self.tabel(k2, [("Kwitansi", 70, "w"), ("Tanggal", 90, "w"), ("Akad", 70, "w"),
                                  ("Total", 120, "e")], 9)
        b2.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.isi_tabel(t2, [(x[0], x[1], x[2], rupiah(x[3])) for x in self.db.query(
            "SELECT NoKwitansi, TglBayar, NoPerjanjian, AngsuranPokok + SewaModalDibayar + DendaAdmin "
            "FROM PEMBAYARAN_ANGSURAN ORDER BY TglBayar DESC, NoKwitansi DESC LIMIT 6")])

    # ----------------------------------------------------- perjanjian gadai
    def hal_akad(self, induk):
        b = self.bilah(induk)
        self.kotak_cari(b, self.cari_akad, lambda: muat())
        self.teks(b, "Status", "kecil", "abu").pack(side="left", padx=(18, 8))
        saring = ttk.Combobox(b, textvariable=self.saring_akad, state="readonly", width=18,
                              values=["Semua", "Aktif", "Lewat Jatuh Tempo", "Lunas"])
        saring.pack(side="left")
        saring.bind("<<ComboboxSelected>>", lambda _: muat())
        self.tombol(b, "+ Akad Baru", self.dialog_akad).pack(side="right")
        self.tombol(b, "Terima Pembayaran", lambda: self.dialog_bayar(self.akad_terpilih)).pack(side="right", padx=8)
        self.tombol(b, "Cetak SBG", lambda: cetak(), "Biasa").pack(side="right")

        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("No. Akad", 80, "w"), ("Tgl Gadai", 90, "w"), ("Jatuh Tempo", 90, "w"),
                                ("Nasabah", 160, "w"), ("Total Pinjaman", 125, "e"), ("Sisa Pokok", 125, "e"),
                                ("Status", 140, "w"), ("Keterangan", 130, "w")], 7)
        bt.pack(fill="both", expand=True, padx=1, pady=1)

        d = self.kartu(induk)
        d.pack(fill="x", pady=(12, 0))
        info = self.teks(d, "Pilih satu perjanjian untuk melihat rinciannya.", "biasa", "abu", justify="left")
        info.pack(anchor="w", padx=16, pady=(12, 8))
        dua = tk.Frame(d, bg=W["kartu"])
        dua.pack(fill="x", padx=16, pady=(0, 14))
        dua.columnconfigure(0, weight=1, uniform="d")
        dua.columnconfigure(1, weight=1, uniform="d")
        self.teks(dua, "Barang Jaminan", "tebal").grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.teks(dua, "Riwayat Pembayaran  (klik dua kali = kwitansi)", "tebal").grid(
            row=0, column=1, sticky="w", pady=(0, 4), padx=(12, 0))
        bb, tb = self.tabel(dua, [("ID", 45, "w"), ("Nama Barang", 150, "w"), ("Kategori", 110, "w"),
                                  ("Taksiran", 105, "e"), ("Pinjaman", 105, "e")], 4)
        bb.grid(row=1, column=0, sticky="nsew")
        br, tr = self.tabel(dua, [("Kwitansi", 70, "w"), ("Tanggal", 85, "w"), ("Pokok", 105, "e"),
                                  ("Sewa Modal", 95, "e"), ("Denda", 75, "e"), ("Kasir", 90, "w")], 4)
        br.grid(row=1, column=1, sticky="nsew", padx=(12, 0))
        tr.bind("<Double-1>", lambda _: self.terpilih(tr) and self.dokumen(
            "Kwitansi Pembayaran", self.db.teks_kwitansi(self.terpilih(tr)[0]), f"{self.terpilih(tr)[0]}.txt"))

        def muat():
            daftar = self.db.daftar_akad(self.cari_akad.get(), self.saring_akad.get())
            self.isi_tabel(tv, [(a["NoPerjanjian"], a["TglGadai"], a["TglJatuhTempo"], a["NamaNasabah"],
                                 rupiah(a["TotalPinjaman"]), rupiah(a["Sisa"]), "● " + a["Label"],
                                 a["Keterangan"]) for a in daftar],
                           [{"Lunas": "lunas", "Lewat Jatuh Tempo": "telat"}.get(a["Label"], "") for a in daftar])
            for item in tv.get_children():
                if tv.item(item, "values")[0] == self.akad_terpilih:
                    tv.selection_set(item)
                    tv.see(item)
                    return
            self.akad_terpilih = None
            rinci()

        def rinci(_=None):
            pilih = self.terpilih(tv)
            if not pilih:
                info.configure(text="Pilih satu perjanjian untuk melihat rinciannya.", fg=W["abu"])
                self.isi_tabel(tb, [])
                self.isi_tabel(tr, [])
                return
            no = self.akad_terpilih = pilih[0]
            a = [x for x in self.db.daftar_akad() if x["NoPerjanjian"] == no][0]
            n = self.db.query("SELECT * FROM NASABAH WHERE IDNasabah = ?", (a["IDNasabah"],))[0]
            baris2 = f"Penaksir: {a['NamaPegawai']}"
            if a["StatusAkad"] == STATUS_AKTIF:
                hari, sewa = self.db.hitung_sewa_modal(no, date.today())
                baris2 += f"     Sewa modal berjalan s.d. hari ini: {rupiah(sewa)} ({hari} hari)"
            info.configure(fg=W["teks"], text=(
                f"{no}   •   {n['NamaNasabah']} ({n['IDNasabah'].strip()})   •   "
                f"KTP {n['NoKTP']}   •   HP {n['NoHP']}\n{baris2}"))
            self.isi_tabel(tb, [(x["IDBarang"], x["NamaBarang"], x["NamaKategori"], rupiah(x["NilaiTaksiran"]),
                                 rupiah(x["NilaiPinjamanBarang"])) for x in self.db.barang_akad(no)])
            self.isi_tabel(tr, [(x[0], x[1], rupiah(x[2]), rupiah(x[3]), rupiah(x[4]), x[5])
                                for x in self.db.riwayat_bayar(no)])

        def cetak():
            if not self.akad_terpilih:
                messagebox.showinfo("Pilih data", "Pilih dulu satu perjanjian pada tabel.")
                return
            self.dokumen("Surat Bukti Gadai", self.db.teks_sbg(self.akad_terpilih),
                         f"{self.akad_terpilih}.txt")

        tv.bind("<<TreeviewSelect>>", rinci)
        muat()

    def dialog_akad(self):
        if self.petugas["RolePegawai"] != ROLE_PENAKSIR:
            messagebox.showinfo("Khusus Penaksir", "Akad gadai hanya dapat dibuat oleh Penaksir.\n"
                                "Gunakan 'Ganti Petugas' di kiri bawah untuk masuk sebagai penaksir.")
            return
        d, f = self.dialog("Akad Gadai Baru", f"Penaksir: {self.petugas['NamaPegawai']} ({self.petugas['IDPegawai']})")
        nasabah = [f"{r[0].strip()} - {r[1]}" for r in self.db.query(
            "SELECT IDNasabah, NamaNasabah FROM NASABAH ORDER BY IDNasabah")]
        kategori = {f"{r[1]}  (Rp {r[2]:,.0f}/hari)".replace(",", "."): r for r in self.db.query(
            "SELECT * FROM KATEGORI_BARANG ORDER BY IDKategori")}
        atas = tk.Frame(f, bg=W["kartu"])
        atas.pack(fill="x")
        c_nasabah = self.isian(atas, 0, "Nasabah", pilihan=nasabah, lebar=30, kolom=0)
        e_tgl = self.isian(atas, 0, "Tanggal gadai (TTTT-BB-HH)", date.today().isoformat(), lebar=20, kolom=1)
        e_tenor = self.isian(atas, 0, "Jangka waktu (hari)", "30", lebar=14, kolom=2)

        self.teks(f, "Barang Jaminan", "tebal").pack(anchor="w", pady=(18, 0))
        tk.Frame(f, bg=W["garis"], height=1).pack(fill="x", pady=(4, 4))
        brg = tk.Frame(f, bg=W["kartu"])
        brg.pack(fill="x")
        e_nama = self.isian(brg, 0, "Nama barang", lebar=30, kolom=0)
        c_kat = self.isian(brg, 0, "Kategori", pilihan=list(kategori), lebar=30, kolom=1)
        e_taksir = self.isian(brg, 1, "Nilai taksiran (Rp)", lebar=30, kolom=0)
        e_pinjam = self.isian(brg, 1, "Nilai pinjaman (Rp)", lebar=30, kolom=1)
        aksi = tk.Frame(f, bg=W["kartu"])
        aksi.pack(fill="x", pady=10)
        bt, tv = self.tabel(f, [("Nama Barang", 190, "w"), ("Kategori", 140, "w"),
                                ("Taksiran", 120, "e"), ("Pinjaman", 120, "e")], 4)
        bt.pack(fill="x")
        total = self.teks(f, "", "tebal", "hijau_tua", justify="right")
        total.pack(anchor="e", pady=(8, 0))
        barang = []

        def gambar():
            self.isi_tabel(tv, [(b[0], b[4], rupiah(b[2]), rupiah(b[3])) for b in barang])
            per_hari = sum(b[5] * b[2] / SATUAN_TAKSIRAN for b in barang)
            total.configure(text=f"Total pinjaman: {rupiah(sum(b[3] for b in barang))}\n"
                                 f"Sewa modal: {rupiah(per_hari)} per hari")

        def tambah():
            if not e_nama.get().strip():
                raise ValueError("Nama barang wajib diisi.")
            if not c_kat.get():
                raise ValueError("Kategori belum tersedia. Tambahkan di menu Kategori & Tarif.")
            taksiran = baca_angka(e_taksir.get(), "Nilai taksiran")
            pinjaman = baca_angka(e_pinjam.get(), "Nilai pinjaman")
            if taksiran <= 0 or pinjaman <= 0:
                raise ValueError("Nilai taksiran dan nilai pinjaman harus lebih dari 0.")
            if pinjaman > taksiran:
                raise ValueError("Nilai pinjaman tidak boleh melebihi nilai taksiran.")
            k = kategori[c_kat.get()]
            barang.append((e_nama.get().strip(), k["IDKategori"], taksiran, pinjaman,
                           k["NamaKategori"], k["TarifSewaModalPerHari"]))
            for e in (e_nama, e_taksir, e_pinjam):
                e.delete(0, "end")
            e_nama.focus_set()
            gambar()

        def buang():
            pilih = tv.selection()
            if pilih:
                del barang[tv.index(pilih[0])]
                gambar()

        self.tombol(aksi, "+ Tambahkan ke Daftar", lambda: self.coba(tambah, d), "Biasa").pack(side="left")
        self.tombol(aksi, "Hapus dari Daftar", buang, "Bahaya").pack(side="left", padx=8)

        def simpan():
            if not c_nasabah.get():
                raise ValueError("Belum ada nasabah. Daftarkan dulu di menu Nasabah.")
            tgl = baca_tanggal(e_tgl.get(), "Tanggal gadai")
            tenor = int(baca_angka(e_tenor.get(), "Jangka waktu"))
            if tenor <= 0:
                raise ValueError("Jangka waktu harus lebih dari 0 hari.")
            no = self.db.buat_perjanjian(c_nasabah.get().split(" - ")[0], self.petugas["IDPegawai"],
                                         tgl, tgl + timedelta(days=tenor), [b[:4] for b in barang])
            d.destroy()
            self.akad_terpilih = no
            self.cari_akad.set("")
            self.saring_akad.set("Semua")
            self.buka("akad")
            self.dokumen("Surat Bukti Gadai", self.db.teks_sbg(no), f"{no}.txt")

        bawah = tk.Frame(f, bg=W["kartu"])
        bawah.pack(fill="x", pady=(16, 0))
        self.tombol(bawah, "Simpan & Terbitkan SBG", lambda: self.coba(simpan, d)).pack(side="right")
        self.tombol(bawah, "Batal", d.destroy, "Biasa").pack(side="right", padx=8)
        gambar()

    def dialog_bayar(self, no):
        if not no:
            messagebox.showinfo("Pilih data", "Pilih dulu satu perjanjian pada tabel.")
            return
        if self.petugas["RolePegawai"] != ROLE_KASIR:
            messagebox.showinfo("Khusus Kasir", "Pembayaran hanya dapat diterima oleh Kasir.\n"
                                "Gunakan 'Ganti Petugas' di kiri bawah untuk masuk sebagai kasir.")
            return
        a = [x for x in self.db.daftar_akad() if x["NoPerjanjian"] == no][0]
        if a["StatusAkad"] == STATUS_LUNAS:
            messagebox.showinfo("Sudah lunas", f"Perjanjian {no} sudah lunas.")
            return
        sisa = a["Sisa"]
        d, f = self.dialog(f"Terima Pembayaran {no}",
                           f"{a['NamaNasabah']}  •  Kasir: {self.petugas['NamaPegawai']}")
        ringkas = tk.Frame(f, bg=W["hijau_muda"])
        ringkas.pack(fill="x")
        for i, (label, nilai, warna) in enumerate([
                ("Sisa pokok", rupiah(sisa), "teks"),
                ("Jatuh tempo", a["TglJatuhTempo"], "teks"),
                ("Keterangan", a["Keterangan"], "merah" if a["SelisihHari"] < 0 else "teks")]):
            sel = tk.Frame(ringkas, bg=W["hijau_muda"])
            sel.grid(row=0, column=i, sticky="w", padx=16, pady=10)
            self.teks(sel, label, "kecil", "abu").pack(anchor="w")
            self.teks(sel, nilai, "tebal", warna).pack(anchor="w")

        form = tk.Frame(f, bg=W["kartu"])
        form.pack(fill="x", pady=(10, 0))
        e_tgl = self.isian(form, 0, "Tanggal bayar (TTTT-BB-HH)", date.today().isoformat(), lebar=26, kolom=0)
        e_pokok = self.isian(form, 0, "Angsuran pokok (Rp)", f"{sisa:.0f}", lebar=26, kolom=1)
        e_sewa = self.isian(form, 1, "Sewa modal (Rp)", lebar=26, kolom=0)
        e_denda = self.isian(form, 1, "Denda administrasi (Rp)", "0", lebar=26, kolom=1)
        catatan = self.teks(f, "", "kecil", "abu", justify="left")
        catatan.pack(anchor="w", pady=(10, 0))
        cepat = tk.Frame(f, bg=W["kartu"])
        cepat.pack(fill="x", pady=(8, 0))
        total = self.teks(f, "", "sub", "hijau_tua")
        total.pack(anchor="e", pady=(12, 0))

        def angka(e):
            try:
                return baca_angka(e.get() or "0", "")
            except ValueError:
                return 0

        def jumlahkan(_=None):
            total.configure(text=f"Total diterima: {rupiah(angka(e_pokok) + angka(e_sewa) + angka(e_denda))}")

        def hitung():
            tgl = baca_tanggal(e_tgl.get(), "Tanggal bayar")
            hari, sewa = self.db.hitung_sewa_modal(no, tgl)
            e_sewa.delete(0, "end")
            e_sewa.insert(0, str(sewa))
            teks = f"Sewa modal dihitung otomatis untuk {hari} hari penyimpanan sejak pembayaran terakhir."
            telat = (tgl - date.fromisoformat(a["TglJatuhTempo"])).days
            if telat > 0:
                teks += f"\nTerlambat {telat} hari dari jatuh tempo - isi denda administrasi bila dikenakan."
            catatan.configure(text=teks)
            jumlahkan()

        def atur_pokok(nilai):
            e_pokok.delete(0, "end")
            e_pokok.insert(0, f"{nilai:.0f}")
            jumlahkan()

        self.tombol(cepat, "Lunasi Semua", lambda: atur_pokok(sisa), "Biasa").pack(side="left")
        self.tombol(cepat, "Bayar Sewa Modal Saja", lambda: atur_pokok(0), "Biasa").pack(side="left", padx=8)
        self.tombol(cepat, "Hitung Ulang Sewa Modal", lambda: self.coba(hitung, d), "Biasa").pack(side="left")
        for e in (e_pokok, e_sewa, e_denda):
            e.bind("<KeyRelease>", jumlahkan)
        e_tgl.bind("<FocusOut>", lambda _: self.coba(hitung, d))

        def simpan():
            kw = self.db.bayar(no, self.petugas["IDPegawai"], baca_tanggal(e_tgl.get(), "Tanggal bayar"),
                               baca_angka(e_pokok.get(), "Angsuran pokok"),
                               baca_angka(e_sewa.get(), "Sewa modal"),
                               baca_angka(e_denda.get(), "Denda administrasi"))
            d.destroy()
            self.segarkan()
            self.dokumen("Kwitansi Pembayaran", self.db.teks_kwitansi(kw), f"{kw}.txt")

        bawah = tk.Frame(f, bg=W["kartu"])
        bawah.pack(fill="x", pady=(16, 0))
        self.tombol(bawah, "Simpan & Cetak Kwitansi", lambda: self.coba(simpan, d)).pack(side="right")
        self.tombol(bawah, "Batal", d.destroy, "Biasa").pack(side="right", padx=8)
        self.coba(hitung, d)

    # ------------------------------------------------------------ pembayaran
    def hal_bayar(self, induk):
        b = self.bilah(induk)
        self.kotak_cari(b, self.cari_bayar, lambda: muat())
        ringkas = self.teks(b, "", "biasa", "abu")
        ringkas.pack(side="left", padx=18)
        self.tombol(b, "Lihat Kwitansi", lambda: lihat()).pack(side="right")
        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("Kwitansi", 80, "w"), ("Tanggal", 95, "w"), ("No. Akad", 85, "w"),
                                ("Nasabah", 170, "w"), ("Pokok", 125, "e"), ("Sewa Modal", 105, "e"),
                                ("Denda", 95, "e"), ("Total", 130, "e"), ("Kasir", 120, "w")], 16)
        bt.pack(fill="both", expand=True, padx=1, pady=1)

        def muat():
            kata = self.cari_bayar.get().strip().lower()
            baris = [r for r in self.db.query(
                "SELECT a.NoKwitansi, a.TglBayar, a.NoPerjanjian, n.NamaNasabah, a.AngsuranPokok, "
                "a.SewaModalDibayar, a.DendaAdmin, g.NamaPegawai FROM PEMBAYARAN_ANGSURAN a "
                "JOIN PERJANJIAN_GADAI p ON p.NoPerjanjian = a.NoPerjanjian "
                "JOIN NASABAH n ON n.IDNasabah = p.IDNasabah "
                "JOIN PEGAWAI g ON g.IDPegawai = a.IDPegawai ORDER BY a.TglBayar DESC, a.NoKwitansi DESC")
                if kata in f"{r[0]} {r[2]} {r[3]}".lower()]
            self.isi_tabel(tv, [(r[0], r[1], r[2], r[3], rupiah(r[4]), rupiah(r[5]), rupiah(r[6]),
                                 rupiah(r[4] + r[5] + r[6]), r[7]) for r in baris])
            ringkas.configure(text=f"{len(baris)} kwitansi  •  total diterima "
                                   f"{rupiah(sum(r[4] + r[5] + r[6] for r in baris))}")

        def lihat(_=None):
            pilih = self.terpilih(tv)
            if not pilih:
                messagebox.showinfo("Pilih data", "Pilih dulu satu kwitansi pada tabel.")
                return
            self.dokumen("Kwitansi Pembayaran", self.db.teks_kwitansi(pilih[0]), f"{pilih[0]}.txt")

        tv.bind("<Double-1>", lihat)
        muat()

    # ------------------------------------------------------------ data master
    def dialog_form(self, judul, kolom, simpan, awal=None):
        """Formulir tambah/ubah. kolom = daftar (label, pilihan atau None)."""
        d, f = self.dialog(judul)
        kontrol = [self.isian(f, i, label, (awal or [""] * len(kolom))[i], pilihan, lebar=40)
                   for i, (label, pilihan) in enumerate(kolom)]
        kontrol[0].focus_set()

        def jalankan():
            if self.coba(lambda: simpan(*[k.get() for k in kontrol]), d):
                d.destroy()
                self.segarkan()

        bawah = tk.Frame(f, bg=W["kartu"])
        bawah.grid(row=len(kolom) * 2, column=0, sticky="e", pady=(18, 0), padx=(0, 16))
        self.tombol(bawah, "Simpan", jalankan).pack(side="right")
        self.tombol(bawah, "Batal", d.destroy, "Biasa").pack(side="right", padx=8)
        d.bind("<Return>", lambda _: jalankan())

    def hapus_terpilih(self, tv, tabel_db, kunci):
        pilih = self.terpilih(tv)
        if not pilih:
            messagebox.showinfo("Pilih data", "Pilih dulu satu baris pada tabel.")
        elif messagebox.askyesno("Hapus data", f"Hapus {pilih[0]} - {pilih[1]}?"):
            # TRIM dipakai agar ID yang tersimpan dengan spasi tetap cocok
            if self.coba(lambda: self.db.hapus(tabel_db, f"TRIM({kunci})", pilih[0])):
                self.segarkan()

    def hal_nasabah(self, induk):
        b = self.bilah(induk)
        self.kotak_cari(b, self.cari_nasabah, lambda: muat())
        kolom = [("Nama lengkap", None), ("No. KTP", None), ("No. HP", None), ("Alamat", None)]
        self.tombol(b, "+ Nasabah Baru", lambda: self.dialog_form(
            "Pendaftaran Nasabah", kolom, self.db.tambah_nasabah)).pack(side="right")
        self.tombol(b, "Ubah", lambda: ubah(), "Biasa").pack(side="right", padx=8)
        self.tombol(b, "Hapus", lambda: self.hapus_terpilih(tv, "NASABAH", "IDNasabah"), "Bahaya").pack(side="right")
        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("ID", 60, "w"), ("Nama Nasabah", 180, "w"), ("No. KTP", 150, "w"),
                                ("No. HP", 125, "w"), ("Alamat", 190, "w"), ("Akad Aktif", 85, "e"),
                                ("Sisa Pinjaman", 135, "e")], 16)
        bt.pack(fill="both", expand=True, padx=1, pady=1)
        akad = [a for a in self.db.daftar_akad() if a["StatusAkad"] == STATUS_AKTIF]

        def muat():
            kata = self.cari_nasabah.get().strip().lower()
            baris = []
            for n in self.db.query("SELECT * FROM NASABAH ORDER BY IDNasabah"):
                if kata in " ".join(str(x) for x in n).lower():
                    milik = [a for a in akad if a["IDNasabah"] == n["IDNasabah"]]
                    baris.append((n[0].strip(), n[1], n[2], n[3], n[4], len(milik),
                                  rupiah(sum(a["Sisa"] for a in milik))))
            self.isi_tabel(tv, baris)

        def ubah(_=None):
            pilih = self.terpilih(tv)
            if not pilih:
                messagebox.showinfo("Pilih data", "Pilih dulu satu nasabah pada tabel.")
                return
            asli = self.db.query("SELECT IDNasabah FROM NASABAH WHERE TRIM(IDNasabah) = ?", (pilih[0],))[0][0]
            self.dialog_form(f"Ubah Data Nasabah {pilih[0]}", kolom,
                             lambda *nilai: self.db.ubah_nasabah(asli, *nilai), list(pilih[1:5]))

        tv.bind("<Double-1>", ubah)
        muat()

    def hal_barang(self, induk):
        b = self.bilah(induk)
        self.teks(b, "Seluruh barang yang pernah dijaminkan. Barang baru dicatat saat membuat akad gadai.",
                  "biasa", "abu").pack(side="left")
        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("ID", 55, "w"), ("Nama Barang", 190, "w"), ("Kategori", 140, "w"),
                                ("Nilai Taksiran", 130, "e"), ("Pinjaman", 130, "e"), ("No. Akad", 85, "w"),
                                ("Pemilik", 160, "w"), ("Posisi Barang", 150, "w")], 17)
        bt.pack(fill="both", expand=True, padx=1, pady=1)
        baris = self.db.query(
            "SELECT b.IDBarang, b.NamaBarang, k.NamaKategori, b.NilaiTaksiran, d.NilaiPinjamanBarang, "
            "p.NoPerjanjian, n.NamaNasabah, p.StatusAkad FROM BARANG_JAMINAN b "
            "JOIN KATEGORI_BARANG k ON k.IDKategori = b.IDKategori "
            "LEFT JOIN DETAIL_GADAI d ON d.IDBarang = b.IDBarang "
            "LEFT JOIN PERJANJIAN_GADAI p ON p.NoPerjanjian = d.NoPerjanjian "
            "LEFT JOIN NASABAH n ON n.IDNasabah = p.IDNasabah ORDER BY b.IDBarang")
        self.isi_tabel(tv, [(r[0], r[1], r[2], rupiah(r[3]), rupiah(r[4] or 0), r[5] or "-", r[6] or "-",
                             "Disimpan di gudang" if r[7] == STATUS_AKTIF else "Sudah ditebus") for r in baris],
                       ["" if r[7] == STATUS_AKTIF else "lunas" for r in baris])

    def hal_kategori(self, induk):
        b = self.bilah(induk)
        self.teks(b, f"Sewa modal = tarif per hari x jumlah hari x (nilai taksiran / {rupiah(SATUAN_TAKSIRAN)})",
                  "biasa", "abu").pack(side="left")
        kolom = [("Nama kategori", None), ("Tarif sewa modal per hari (Rp)", None)]
        self.tombol(b, "+ Kategori Baru", lambda: self.dialog_form(
            "Kategori Barang Baru", kolom,
            lambda nama, tarif: self.db.tambah_kategori(nama, baca_angka(tarif, "Tarif sewa modal")))).pack(side="right")
        self.tombol(b, "Ubah", lambda: ubah(), "Biasa").pack(side="right", padx=8)
        self.tombol(b, "Hapus", lambda: self.hapus_terpilih(tv, "KATEGORI_BARANG", "IDKategori"),
                    "Bahaya").pack(side="right")
        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("ID", 90, "w"), ("Nama Kategori", 280, "w"),
                                ("Tarif Sewa Modal / Hari", 170, "e"), ("Jumlah Barang", 130, "e")], 16)
        bt.pack(fill="both", expand=True, padx=1, pady=1)
        self.isi_tabel(tv, [(r[0], r[1], rupiah(r[2]), r[3]) for r in self.db.query(
            "SELECT k.IDKategori, k.NamaKategori, k.TarifSewaModalPerHari, COUNT(b.IDBarang) "
            "FROM KATEGORI_BARANG k LEFT JOIN BARANG_JAMINAN b ON b.IDKategori = k.IDKategori "
            "GROUP BY k.IDKategori ORDER BY k.IDKategori")])

        def ubah(_=None):
            pilih = self.terpilih(tv)
            if not pilih:
                messagebox.showinfo("Pilih data", "Pilih dulu satu kategori pada tabel.")
                return
            self.dialog_form(f"Ubah Kategori {pilih[0]}", kolom,
                             lambda nama, tarif: self.db.ubah_kategori(pilih[0], nama, baca_angka(tarif, "Tarif sewa modal")),
                             [pilih[1], pilih[2]])

        tv.bind("<Double-1>", ubah)

    def hal_pegawai(self, induk):
        b = self.bilah(induk)
        self.teks(b, "Penaksir membuat akad gadai; kasir menerima pembayaran.", "biasa", "abu").pack(side="left")
        role = {r[1]: r[0] for r in self.db.query("SELECT * FROM ROLE_PEGAWAI ORDER BY RolePegawai")}
        self.tombol(b, "+ Pegawai Baru", lambda: self.dialog_form(
            "Pegawai Baru", [("Nama pegawai", None), ("Role", list(role))],
            lambda nama, r: self.db.tambah_pegawai(nama, role[r]))).pack(side="right")
        self.tombol(b, "Hapus", lambda: hapus(), "Bahaya").pack(side="right", padx=8)
        k = self.kartu(induk)
        k.pack(fill="both", expand=True)
        bt, tv = self.tabel(k, [("ID", 80, "w"), ("Nama Pegawai", 260, "w"), ("Role", 200, "w"),
                                ("Akad Dicatat", 130, "e"), ("Kwitansi Diterbitkan", 160, "e")], 16)
        bt.pack(fill="both", expand=True, padx=1, pady=1)
        self.isi_tabel(tv, self.db.query(
            "SELECT g.IDPegawai, g.NamaPegawai, r.role_pegawai_info, "
            "(SELECT COUNT(*) FROM PERJANJIAN_GADAI p WHERE p.IDPegawai = g.IDPegawai), "
            "(SELECT COUNT(*) FROM PEMBAYARAN_ANGSURAN a WHERE a.IDPegawai = g.IDPegawai) "
            "FROM PEGAWAI g JOIN ROLE_PEGAWAI r ON r.RolePegawai = g.RolePegawai ORDER BY g.IDPegawai"))

        def hapus():
            pilih = self.terpilih(tv)
            if pilih and pilih[0] == self.petugas["IDPegawai"]:
                messagebox.showinfo("Tidak dapat dihapus", "Anda sedang masuk sebagai pegawai ini.")
                return
            self.hapus_terpilih(tv, "PEGAWAI", "IDPegawai")


if __name__ == "__main__":
    Aplikasi().mainloop()

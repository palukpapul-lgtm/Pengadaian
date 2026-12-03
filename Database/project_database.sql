-- =====================================================================
-- PROYEK BASIS DATA - SCRIPT SQL LENGKAP (TAHAP 4 DAN TAHAP 5)
-- Studi kasus : Sistem Informasi Gadai pada Pegadaian
-- DBMS        : MySQL 8
--
-- ISI SCRIPT
--   BAGIAN I  - IMPLEMENTASI DATABASE (Tahap 4)
--       1. Tabel referensi      2. Tabel master      3. Tabel transaksi
--       4. Data contoh (dummy)  5. Pemeriksaan jumlah baris
--   BAGIAN II - IMPLEMENTASI SQL (Tahap 5)
--       A. SELECT, WHERE, ORDER BY, DISTINCT
--       B. INSERT, UPDATE, DELETE
--       C. COUNT, SUM, AVG, MIN, MAX
--       D. GROUP BY dan HAVING
--       E. INNER JOIN dan LEFT OUTER JOIN
--       F. Delapan query analitis sesuai kebutuhan informasi (Laporan I)
--
-- CARA PAKAI (MySQL Workbench)
--   Seluruh script : File > Open SQL Script > pilih file ini > ikon petir.
--   Satu query saja: letakkan kursor pada query itu, tekan Ctrl+Enter.
--   Script dapat dijalankan berulang kali dengan hasil yang sama.
--
-- PERHATIAN
--   Script ini menghapus database `pegadaian` yang lama lalu membuatnya
--   ulang, sehingga isinya kembali ke data contoh di bawah.
-- =====================================================================

-- #####################################################################
-- BAGIAN I - IMPLEMENTASI DATABASE (TAHAP 4)
-- #####################################################################

DROP DATABASE IF EXISTS pegadaian;
CREATE DATABASE pegadaian CHARACTER SET utf8mb4;
USE pegadaian;

-- ---------------------------------------------------------------------
-- 1. TABEL REFERENSI
-- ---------------------------------------------------------------------
CREATE TABLE STATUS_AKAD (
    StatusAkad        INT          NOT NULL,
    status_akad_info  VARCHAR(30)  NOT NULL,
    CONSTRAINT pk_status_akad PRIMARY KEY (StatusAkad)
) ENGINE=InnoDB;

CREATE TABLE ROLE_PEGAWAI (
    RolePegawai        INT          NOT NULL,
    role_pegawai_info  VARCHAR(30)  NOT NULL,
    CONSTRAINT pk_role_pegawai PRIMARY KEY (RolePegawai)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. TABEL MASTER
-- ---------------------------------------------------------------------
CREATE TABLE NASABAH (
    IDNasabah    VARCHAR(10)   NOT NULL,
    NamaNasabah  VARCHAR(100)  NOT NULL,
    NoKTP        VARCHAR(20)   NOT NULL,
    NoHP         VARCHAR(20),
    Alamat       VARCHAR(200),
    CONSTRAINT pk_nasabah PRIMARY KEY (IDNasabah),
    CONSTRAINT uq_nasabah_noktp UNIQUE (NoKTP)                 -- NoKTP candidate key: tidak boleh ganda
) ENGINE=InnoDB;

CREATE TABLE PEGAWAI (
    IDPegawai    VARCHAR(10)   NOT NULL,
    NamaPegawai  VARCHAR(100)  NOT NULL,
    RolePegawai  INT           NOT NULL,
    CONSTRAINT pk_pegawai PRIMARY KEY (IDPegawai),
    CONSTRAINT fk_pegawai_role FOREIGN KEY (RolePegawai)
        REFERENCES ROLE_PEGAWAI (RolePegawai)
) ENGINE=InnoDB;

CREATE TABLE KATEGORI_BARANG (
    IDKategori             VARCHAR(10)    NOT NULL,
    NamaKategori           VARCHAR(100)   NOT NULL,
    TarifSewaModalPerHari  DECIMAL(12,2)  NOT NULL,
    CONSTRAINT pk_kategori_barang PRIMARY KEY (IDKategori),
    CONSTRAINT chk_kategori_tarif CHECK (TarifSewaModalPerHari >= 0)
) ENGINE=InnoDB;

CREATE TABLE BARANG_JAMINAN (
    IDBarang       VARCHAR(10)    NOT NULL,
    NamaBarang     VARCHAR(100)   NOT NULL,
    NilaiTaksiran  DECIMAL(15,2)  NOT NULL,
    IDKategori     VARCHAR(10)    NOT NULL,
    CONSTRAINT pk_barang_jaminan PRIMARY KEY (IDBarang),
    CONSTRAINT fk_barang_kategori FOREIGN KEY (IDKategori)
        REFERENCES KATEGORI_BARANG (IDKategori),
    CONSTRAINT chk_barang_taksiran CHECK (NilaiTaksiran > 0)   -- R6
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. TABEL TRANSAKSI
-- ---------------------------------------------------------------------
CREATE TABLE PERJANJIAN_GADAI (
    NoPerjanjian   VARCHAR(10)    NOT NULL,
    TglGadai       DATE           NOT NULL,
    TglJatuhTempo  DATE           NOT NULL,
    TotalPinjaman  DECIMAL(15,2)  NOT NULL,
    StatusAkad     INT            NOT NULL,
    IDNasabah      VARCHAR(10)    NOT NULL,
    IDPegawai      VARCHAR(10)    NOT NULL,
    CONSTRAINT pk_perjanjian_gadai PRIMARY KEY (NoPerjanjian),
    CONSTRAINT fk_perjanjian_status FOREIGN KEY (StatusAkad)
        REFERENCES STATUS_AKAD (StatusAkad),
    CONSTRAINT fk_perjanjian_nasabah FOREIGN KEY (IDNasabah)
        REFERENCES NASABAH (IDNasabah),
    CONSTRAINT fk_perjanjian_pegawai FOREIGN KEY (IDPegawai)
        REFERENCES PEGAWAI (IDPegawai),
    CONSTRAINT chk_perjanjian_total CHECK (TotalPinjaman > 0)
) ENGINE=InnoDB;

-- Tabel asosiatif: menguraikan relasi M:N antara PERJANJIAN_GADAI dan BARANG_JAMINAN
CREATE TABLE DETAIL_GADAI (
    NoPerjanjian         VARCHAR(10)    NOT NULL,
    IDBarang             VARCHAR(10)    NOT NULL,
    NilaiPinjamanBarang  DECIMAL(15,2)  NOT NULL,
    CONSTRAINT pk_detail_gadai PRIMARY KEY (NoPerjanjian, IDBarang),
    CONSTRAINT fk_detail_perjanjian FOREIGN KEY (NoPerjanjian)
        REFERENCES PERJANJIAN_GADAI (NoPerjanjian),
    CONSTRAINT fk_detail_barang FOREIGN KEY (IDBarang)
        REFERENCES BARANG_JAMINAN (IDBarang),
    CONSTRAINT chk_detail_pinjaman CHECK (NilaiPinjamanBarang > 0)   -- R6
) ENGINE=InnoDB;

CREATE TABLE PEMBAYARAN_ANGSURAN (
    NoKwitansi        VARCHAR(10)    NOT NULL,
    TglBayar          DATE           NOT NULL,
    AngsuranPokok     DECIMAL(15,2)  NOT NULL,
    SewaModalDibayar  DECIMAL(15,2)  NOT NULL,
    DendaAdmin        DECIMAL(15,2)  NOT NULL,
    NoPerjanjian      VARCHAR(10)    NOT NULL,
    IDPegawai         VARCHAR(10)    NOT NULL,
    CONSTRAINT pk_pembayaran_angsuran PRIMARY KEY (NoKwitansi),
    CONSTRAINT fk_pembayaran_perjanjian FOREIGN KEY (NoPerjanjian)
        REFERENCES PERJANJIAN_GADAI (NoPerjanjian),
    CONSTRAINT fk_pembayaran_pegawai FOREIGN KEY (IDPegawai)
        REFERENCES PEGAWAI (IDPegawai),
    CONSTRAINT chk_pembayaran_pokok CHECK (AngsuranPokok >= 0),
    CONSTRAINT chk_pembayaran_sewa  CHECK (SewaModalDibayar >= 0),
    CONSTRAINT chk_pembayaran_denda CHECK (DendaAdmin >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. DATA CONTOH (dummy)
--    Urutan INSERT mengikuti ketergantungan foreign key:
--    referensi -> master -> transaksi.
-- ---------------------------------------------------------------------
INSERT INTO STATUS_AKAD (StatusAkad, status_akad_info) VALUES
    (1, 'Aktif'),
    (2, 'Lunas');

INSERT INTO ROLE_PEGAWAI (RolePegawai, role_pegawai_info) VALUES
    (1, 'Penaksir'),
    (2, 'Kasir');

INSERT INTO NASABAH (IDNasabah, NamaNasabah, NoKTP, NoHP, Alamat) VALUES
    ('N01', 'Made Adhiyaksa',   '51080101010001', '081234567890', 'Singaraja, Bali'),
    ('N02', 'Ni Putu Ayu',      '51080102020002', '081987654321', 'Denpasar, Bali'),
    ('N03', 'I Wayan Soma',     '51080103030003', '087865432109', 'Buleleng, Bali'),
    ('N04', 'Komang Sari Dewi', '51080104040004', '081338889999', 'Tabanan, Bali'),
    ('N05', 'Putu Arya Wijaya', '51080105050005', '085737771111', 'Gianyar, Bali');

INSERT INTO PEGAWAI (IDPegawai, NamaPegawai, RolePegawai) VALUES
    ('P01', 'Gede Rama',   1),
    ('P02', 'Luh Shinta',  2),
    ('P03', 'Kadek Dwi',   1),
    ('P04', 'Ayu Lestari', 2);

INSERT INTO KATEGORI_BARANG (IDKategori, NamaKategori, TarifSewaModalPerHari) VALUES
    ('KAT01', 'Emas & Perhiasan', 1000),
    ('KAT02', 'Elektronik',       1500),
    ('KAT03', 'Kendaraan',        2000),
    ('KAT04', 'Kamera & Lensa',   1500);

INSERT INTO BARANG_JAMINAN (IDBarang, NamaBarang, NilaiTaksiran, IDKategori) VALUES
    ('B01', 'Cincin Emas 10 Gram',   12000000, 'KAT01'),
    ('B02', 'Laptop ASUS ROG',       15000000, 'KAT02'),
    ('B03', 'HP Samsung S21 FE',      5000000, 'KAT02'),
    ('B04', 'Honda Vario 160cc',     20000000, 'KAT03'),
    ('B05', 'Emas Batangan 25 Gram', 30000000, 'KAT01'),
    ('B06', 'MacBook Pro M2',        22000000, 'KAT02'),
    ('B07', 'iPhone 15 Pro',         16000000, 'KAT02'),
    ('B08', 'Honda PCX 160cc',       32000000, 'KAT03'),
    ('B09', 'Kalung Emas 15 Gram',   18000000, 'KAT01'),
    ('B10', 'Yamaha NMAX 155cc',     27000000, 'KAT03'),
    ('B11', 'iPad Air 5',             9000000, 'KAT02'),
    ('B12', 'Gelang Emas 8 Gram',     9600000, 'KAT01');

INSERT INTO PERJANJIAN_GADAI
    (NoPerjanjian, TglGadai, TglJatuhTempo, TotalPinjaman, StatusAkad, IDNasabah, IDPegawai) VALUES
    ('SBG001', '2026-09-01', '2026-10-01', 10000000, 2, 'N01', 'P01'),
    ('SBG002', '2026-09-15', '2026-10-15', 12000000, 1, 'N02', 'P01'),
    ('SBG003', '2026-10-01', '2026-11-01', 15000000, 1, 'N01', 'P01'),
    ('SBG004', '2026-10-10', '2026-11-10', 25000000, 1, 'N03', 'P01'),
    ('SBG005', '2026-10-15', '2026-11-15', 25000000, 1, 'N02', 'P01'),
    ('SBG006', '2026-10-20', '2026-11-20', 24000000, 1, 'N01', 'P01'),
    ('SBG007', '2026-10-28', '2026-11-27', 14000000, 2, 'N04', 'P03'),
    ('SBG008', '2026-11-02', '2026-12-02', 20000000, 1, 'N03', 'P03'),
    ('SBG009', '2026-11-05', '2026-12-05', 13500000, 1, 'N04', 'P01');

-- TotalPinjaman tiap perjanjian = jumlah NilaiPinjamanBarang pada rinciannya
INSERT INTO DETAIL_GADAI (NoPerjanjian, IDBarang, NilaiPinjamanBarang) VALUES
    ('SBG001', 'B01', 10000000),
    ('SBG002', 'B02',  8000000),
    ('SBG002', 'B03',  4000000),
    ('SBG003', 'B04', 15000000),
    ('SBG004', 'B05', 25000000),
    ('SBG005', 'B06', 15000000),
    ('SBG005', 'B07', 10000000),
    ('SBG006', 'B08', 24000000),
    ('SBG007', 'B09', 14000000),
    ('SBG008', 'B10', 20000000),
    ('SBG009', 'B11',  6000000),
    ('SBG009', 'B12',  7500000);

INSERT INTO PEMBAYARAN_ANGSURAN
    (NoKwitansi, TglBayar, AngsuranPokok, SewaModalDibayar, DendaAdmin, NoPerjanjian, IDPegawai) VALUES
    ('KW001', '2026-10-01', 10000000, 120000,     0, 'SBG001', 'P02'),
    ('KW002', '2026-10-15',  2000000, 180000,     0, 'SBG002', 'P02'),
    ('KW003', '2026-10-25',  5000000,   3000,     0, 'SBG004', 'P02'),
    ('KW004', '2026-11-01',  5000000, 124000,     0, 'SBG003', 'P02'),
    ('KW005', '2026-11-10', 10000000, 148200,     0, 'SBG005', 'P04'),
    ('KW006', '2026-11-12',  5000000,  54000, 20000, 'SBG004', 'P04'),
    ('KW007', '2026-11-14', 14000000,  30600,     0, 'SBG007', 'P04'),
    ('KW008', '2026-11-15',  3000000,  93000, 50000, 'SBG002', 'P02');

-- ---------------------------------------------------------------------
-- 5. PEMERIKSAAN SINGKAT: jumlah baris tiap tabel
-- ---------------------------------------------------------------------
SELECT 'STATUS_AKAD' AS Tabel, COUNT(*) AS JumlahBaris FROM STATUS_AKAD
UNION ALL SELECT 'ROLE_PEGAWAI',        COUNT(*) FROM ROLE_PEGAWAI
UNION ALL SELECT 'NASABAH',             COUNT(*) FROM NASABAH
UNION ALL SELECT 'PEGAWAI',             COUNT(*) FROM PEGAWAI
UNION ALL SELECT 'KATEGORI_BARANG',     COUNT(*) FROM KATEGORI_BARANG
UNION ALL SELECT 'BARANG_JAMINAN',      COUNT(*) FROM BARANG_JAMINAN
UNION ALL SELECT 'PERJANJIAN_GADAI',    COUNT(*) FROM PERJANJIAN_GADAI
UNION ALL SELECT 'DETAIL_GADAI',        COUNT(*) FROM DETAIL_GADAI
UNION ALL SELECT 'PEMBAYARAN_ANGSURAN', COUNT(*) FROM PEMBAYARAN_ANGSURAN;

-- #####################################################################
-- BAGIAN II - IMPLEMENTASI SQL (TAHAP 5)
-- Setiap query diberi kode (A1, B1, ... F8) dan keterangan tujuannya.
-- #####################################################################

-- =====================================================================
-- BAGIAN A. SELECT, WHERE, ORDER BY, DISTINCT
-- =====================================================================

-- A1. SELECT + WHERE + ORDER BY
--     Barang jaminan bernilai taksiran minimal Rp 15.000.000, dari yang termahal.
SELECT IDBarang, NamaBarang, NilaiTaksiran
FROM BARANG_JAMINAN
WHERE NilaiTaksiran >= 15000000
ORDER BY NilaiTaksiran DESC;

-- A2. WHERE dengan rentang tanggal
--     Perjanjian gadai yang dibuat selama Oktober 2026, urut tanggal.
SELECT NoPerjanjian, TglGadai, TglJatuhTempo, TotalPinjaman
FROM PERJANJIAN_GADAI
WHERE TglGadai BETWEEN '2026-10-01' AND '2026-10-31'
ORDER BY TglGadai;

-- A3. DISTINCT
--     Nasabah mana saja yang pernah membuat perjanjian gadai (tanpa pengulangan).
SELECT DISTINCT IDNasabah
FROM PERJANJIAN_GADAI
ORDER BY IDNasabah;

-- =====================================================================
-- BAGIAN B. INSERT, UPDATE, DELETE
--     Ketiga perintah memakai nasabah percobaan N99 yang dihapus lagi di
--     akhir, sehingga data contoh tidak berubah dan bagian ini bisa diulang.
-- =====================================================================

-- B1. INSERT: mendaftarkan nasabah baru.
INSERT INTO NASABAH (IDNasabah, NamaNasabah, NoKTP, NoHP, Alamat)
VALUES ('N99', 'Nasabah Percobaan', '51080199990099',
        '081200000000', 'Singaraja, Bali');

SELECT * FROM NASABAH WHERE IDNasabah = 'N99';

-- B2. UPDATE: nasabah mengganti nomor HP dan alamat.
UPDATE NASABAH
SET NoHP = '081299999999', Alamat = 'Denpasar, Bali'
WHERE IDNasabah = 'N99';

SELECT * FROM NASABAH WHERE IDNasabah = 'N99';

-- B3. DELETE: menghapus nasabah yang belum memiliki perjanjian gadai.
--     (Nasabah yang sudah punya perjanjian tidak bisa dihapus karena foreign key.)
DELETE FROM NASABAH
WHERE IDNasabah = 'N99';

SELECT COUNT(*) AS SisaN99 FROM NASABAH WHERE IDNasabah = 'N99';

-- =====================================================================
-- BAGIAN C. FUNGSI AGREGAT: COUNT, SUM, AVG, MIN, MAX
-- =====================================================================

-- C1. Ringkasan seluruh perjanjian gadai.
SELECT COUNT(*)           AS JumlahPerjanjian,
       SUM(TotalPinjaman) AS TotalPinjaman,
       ROUND(AVG(TotalPinjaman), 2) AS RataRataPinjaman,
       MIN(TotalPinjaman) AS PinjamanTerkecil,
       MAX(TotalPinjaman) AS PinjamanTerbesar
FROM PERJANJIAN_GADAI;

-- C2. Ringkasan penerimaan dari seluruh kwitansi pembayaran.
SELECT COUNT(*)              AS JumlahKwitansi,
       SUM(AngsuranPokok)    AS TotalPokokDiterima,
       SUM(SewaModalDibayar) AS TotalSewaModal,
       SUM(DendaAdmin)       AS TotalDenda,
       MIN(TglBayar)         AS PembayaranPertama,
       MAX(TglBayar)         AS PembayaranTerakhir
FROM PEMBAYARAN_ANGSURAN;

-- =====================================================================
-- BAGIAN D. GROUP BY dan HAVING
-- =====================================================================

-- D1. GROUP BY: jumlah perjanjian dan total pinjaman tiap nasabah.
SELECT IDNasabah,
       COUNT(*)           AS JumlahPerjanjian,
       SUM(TotalPinjaman) AS TotalPinjaman
FROM PERJANJIAN_GADAI
GROUP BY IDNasabah
ORDER BY TotalPinjaman DESC;

-- D2. GROUP BY + HAVING: perjanjian yang menjaminkan lebih dari satu barang.
SELECT NoPerjanjian,
       COUNT(*)                 AS JumlahBarang,
       SUM(NilaiPinjamanBarang) AS TotalPinjaman
FROM DETAIL_GADAI
GROUP BY NoPerjanjian
HAVING COUNT(*) > 1;

-- =====================================================================
-- BAGIAN E. JOIN
-- =====================================================================

-- E1. INNER JOIN: daftar perjanjian lengkap dengan nama nasabah, penaksir, dan status.
SELECT p.NoPerjanjian, p.TglGadai, n.NamaNasabah, g.NamaPegawai AS Penaksir,
       p.TotalPinjaman, s.status_akad_info AS Status
FROM PERJANJIAN_GADAI p
INNER JOIN NASABAH n     ON n.IDNasabah  = p.IDNasabah
INNER JOIN PEGAWAI g     ON g.IDPegawai  = p.IDPegawai
INNER JOIN STATUS_AKAD s ON s.StatusAkad = p.StatusAkad
ORDER BY p.NoPerjanjian;

-- E2. INNER JOIN lewat tabel asosiatif: barang apa saja pada tiap perjanjian.
SELECT d.NoPerjanjian, b.NamaBarang, k.NamaKategori,
       b.NilaiTaksiran, d.NilaiPinjamanBarang
FROM DETAIL_GADAI d
INNER JOIN BARANG_JAMINAN b  ON b.IDBarang   = d.IDBarang
INNER JOIN KATEGORI_BARANG k ON k.IDKategori = b.IDKategori
ORDER BY d.NoPerjanjian, b.NamaBarang;

-- E3. LEFT OUTER JOIN: semua nasabah, termasuk yang belum pernah menggadai.
--     Nasabah tanpa perjanjian tetap tampil dengan jumlah 0.
SELECT n.IDNasabah, n.NamaNasabah, COUNT(p.NoPerjanjian) AS JumlahPerjanjian
FROM NASABAH n
LEFT JOIN PERJANJIAN_GADAI p ON p.IDNasabah = n.IDNasabah
GROUP BY n.IDNasabah, n.NamaNasabah
ORDER BY n.IDNasabah;

-- =====================================================================
-- BAGIAN F. QUERY ANALITIS
--     Nomor kebutuhan mengacu pada tabel "Kebutuhan Informasi" di Laporan I.
-- =====================================================================

-- F1. (Kebutuhan 1) Perjanjian aktif yang sudah melewati jatuh tempo, sisa pokoknya,
--     dan lama keterlambatan, diurutkan dari yang paling lama terlambat.
SELECT p.NoPerjanjian, n.NamaNasabah, n.NoHP, p.TglJatuhTempo,
       DATEDIFF(CURDATE(), p.TglJatuhTempo)                 AS HariTerlambat,
       p.TotalPinjaman - COALESCE(SUM(a.AngsuranPokok), 0)  AS SisaPokok
FROM PERJANJIAN_GADAI p
INNER JOIN NASABAH n            ON n.IDNasabah    = p.IDNasabah
LEFT JOIN PEMBAYARAN_ANGSURAN a ON a.NoPerjanjian = p.NoPerjanjian
WHERE p.StatusAkad = 1
  AND p.TglJatuhTempo < CURDATE()
GROUP BY p.NoPerjanjian, n.NamaNasabah, n.NoHP, p.TglJatuhTempo, p.TotalPinjaman
ORDER BY HariTerlambat DESC;

-- F2. (Kebutuhan 2) Sisa pokok tiap perjanjian aktif. Baris terakhir (ROLLUP) adalah
--     total pinjaman yang masih beredar.
SELECT COALESCE(p.NoPerjanjian, 'TOTAL BEREDAR')                 AS NoPerjanjian,
       SUM(p.TotalPinjaman)                                      AS TotalPinjaman,
       SUM(COALESCE(b.PokokDibayar, 0))                          AS PokokDibayar,
       SUM(p.TotalPinjaman - COALESCE(b.PokokDibayar, 0))        AS SisaPokok
FROM PERJANJIAN_GADAI p
LEFT JOIN (SELECT NoPerjanjian, SUM(AngsuranPokok) AS PokokDibayar
           FROM PEMBAYARAN_ANGSURAN
           GROUP BY NoPerjanjian) b ON b.NoPerjanjian = p.NoPerjanjian
WHERE p.StatusAkad = 1
GROUP BY p.NoPerjanjian WITH ROLLUP;

-- F3. (Kebutuhan 3) Riwayat perjanjian dan pembayaran seorang nasabah (contoh: N01):
--     tiap perjanjian beserta jumlah kwitansi, pokok yang sudah dibayar, sisa pokok,
--     total sewa modal yang dibayar, dan statusnya. Ganti 'N01' untuk nasabah lain.
SELECT p.NoPerjanjian, p.TglGadai, p.TglJatuhTempo, p.TotalPinjaman,
       COUNT(a.NoKwitansi)                                  AS JumlahKwitansi,
       COALESCE(SUM(a.AngsuranPokok), 0)                    AS PokokDibayar,
       p.TotalPinjaman - COALESCE(SUM(a.AngsuranPokok), 0)  AS SisaPokok,
       COALESCE(SUM(a.SewaModalDibayar), 0)                 AS SewaModalDibayar,
       s.status_akad_info                                   AS Status
FROM PERJANJIAN_GADAI p
INNER JOIN STATUS_AKAD s        ON s.StatusAkad   = p.StatusAkad
LEFT JOIN PEMBAYARAN_ANGSURAN a ON a.NoPerjanjian = p.NoPerjanjian
WHERE p.IDNasabah = 'N01'
GROUP BY p.NoPerjanjian, p.TglGadai, p.TglJatuhTempo,
         p.TotalPinjaman, s.status_akad_info
ORDER BY p.TglGadai;

-- F4. (Kebutuhan 4) Penerimaan sewa modal dan denda per bulan.
SELECT DATE_FORMAT(TglBayar, '%Y-%m') AS Bulan,
       COUNT(*)                       AS JumlahKwitansi,
       SUM(SewaModalDibayar)          AS TotalSewaModal,
       SUM(DendaAdmin)                AS TotalDenda,
       SUM(SewaModalDibayar + DendaAdmin) AS TotalPendapatan
FROM PEMBAYARAN_ANGSURAN
GROUP BY DATE_FORMAT(TglBayar, '%Y-%m')
ORDER BY Bulan;

-- F5. (Kebutuhan 5) Jumlah barang, total taksiran, dan total pinjaman tiap kategori.
--     LEFT JOIN dipakai agar kategori yang belum memiliki barang tetap tampil.
SELECT k.IDKategori, k.NamaKategori,
       COUNT(b.IDBarang)                         AS JumlahBarang,
       COALESCE(SUM(b.NilaiTaksiran), 0)         AS TotalTaksiran,
       COALESCE(SUM(d.NilaiPinjamanBarang), 0)   AS TotalPinjaman
FROM KATEGORI_BARANG k
LEFT JOIN BARANG_JAMINAN b ON b.IDKategori = k.IDKategori
LEFT JOIN DETAIL_GADAI d   ON d.IDBarang   = b.IDBarang
GROUP BY k.IDKategori, k.NamaKategori
ORDER BY TotalPinjaman DESC;

-- F6. (Kebutuhan 6) Barang jaminan yang masih disimpan (perjanjiannya masih aktif),
--     beserta pemilik dan sewa modal per harinya.
--     Sewa modal per hari = tarif kategori x (nilai taksiran / 10.000.000).
SELECT b.IDBarang, b.NamaBarang, k.NamaKategori, n.NamaNasabah AS Pemilik,
       p.NoPerjanjian, p.TglJatuhTempo,
       ROUND(k.TarifSewaModalPerHari * b.NilaiTaksiran / 10000000) AS SewaModalPerHari
FROM BARANG_JAMINAN b
INNER JOIN KATEGORI_BARANG k  ON k.IDKategori   = b.IDKategori
INNER JOIN DETAIL_GADAI d     ON d.IDBarang     = b.IDBarang
INNER JOIN PERJANJIAN_GADAI p ON p.NoPerjanjian = d.NoPerjanjian
INNER JOIN NASABAH n          ON n.IDNasabah    = p.IDNasabah
WHERE p.StatusAkad = 1
ORDER BY p.TglJatuhTempo, b.IDBarang;

-- F7. (Kebutuhan 7) Kinerja pegawai: jumlah perjanjian yang dicatat penaksir dan
--     jumlah kwitansi yang diterbitkan kasir. Pegawai tanpa transaksi tetap tampil.
SELECT g.IDPegawai, g.NamaPegawai, r.role_pegawai_info AS Peran,
       COUNT(DISTINCT p.NoPerjanjian) AS JumlahPerjanjian,
       COUNT(DISTINCT a.NoKwitansi)   AS JumlahKwitansi
FROM PEGAWAI g
INNER JOIN ROLE_PEGAWAI r       ON r.RolePegawai = g.RolePegawai
LEFT JOIN PERJANJIAN_GADAI p    ON p.IDPegawai   = g.IDPegawai
LEFT JOIN PEMBAYARAN_ANGSURAN a ON a.IDPegawai   = g.IDPegawai
GROUP BY g.IDPegawai, g.NamaPegawai, r.role_pegawai_info
ORDER BY g.IDPegawai;

-- F8. (Kebutuhan 8) Nasabah terdaftar yang tidak memiliki perjanjian aktif
--     (belum pernah menggadai, atau semua perjanjiannya sudah lunas).
SELECT n.IDNasabah, n.NamaNasabah, n.NoHP
FROM NASABAH n
LEFT JOIN PERJANJIAN_GADAI p ON p.IDNasabah = n.IDNasabah AND p.StatusAkad = 1
WHERE p.NoPerjanjian IS NULL
ORDER BY n.IDNasabah;

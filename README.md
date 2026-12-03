# Sistem Informasi Gadai Pegadaian (SIGADAI)

Proyek Basis Data: perancangan dan implementasi basis data untuk layanan gadai konvensional di unit Pegadaian, lengkap dengan aplikasi desktop berbasis Python yang terhubung ke MySQL.

## Anggota Kelompok

| Nama | NIM | Tahap |
|---|---|---|
| Kadek Hadi Wisnu Chandra | 2515101103 | 1, 3, 5, 7 |
| Nyoman Adiyaksa Tangkas Sukmawardana | 2515101128 | 2, 4, 6, 8 |

## Isi Repository

```
├── README.md
├── laporan/
│   ├── Laporan_I_Rancangan_Pegadaian.docx      (A) Tahap 1–3: analisis, normalisasi, ERD
│   ├── Pengadaian1.xlsx                        (A) Lembar normalisasi UNF → 1NF → 2NF → 3NF
│   ├── Laporan_II_Implementasi_Pegadaian.docx  (D) Tahap 4–8: implementasi, query, aplikasi, pengujian
│   ├── erd_konseptual.dot                      Skrip ERD konseptual (Graphviz)
│   └── erd_final.dot                           Skrip ERD final (Graphviz)
├── database/
│   └── project_database.sql                    (B) DDL 9 tabel, data contoh, dan 21 query
└── aplikasi/
    ├── pegadaian_app.py                        (C) Source code aplikasi SIGADAI
    └── requirements.txt                        (C) Library Python yang dibutuhkan
```

## Struktur Basis Data

Terdapat 9 tabel dalam bentuk 3NF:

| Tabel | Keterangan |
|---|---|
| `STATUS_AKAD` | Status perjanjian (Aktif, Lunas) |
| `ROLE_PEGAWAI` | Peran pegawai (Penaksir, Kasir) |
| `NASABAH` | Data nasabah |
| `PEGAWAI` | Data pegawai unit |
| `KATEGORI_BARANG` | Kategori barang jaminan dan tarif sewa modal per hari |
| `BARANG_JAMINAN` | Barang yang digadaikan beserta nilai taksiran |
| `PERJANJIAN_GADAI` | Surat Bukti Gadai (SBG) |
| `DETAIL_GADAI` | Rincian barang dan uang pinjaman per perjanjian |
| `PEMBAYARAN_ANGSURAN` | Pembayaran pokok, sewa modal, dan denda |

## Kebutuhan

- MySQL Server 8.x dan MySQL Workbench
- Python 3.10 atau lebih baru (dengan Tkinter, sudah bawaan installer Python di Windows)

## Cara Menjalankan

1. **Siapkan database.** Buka MySQL Workbench, sambungkan ke server lokal, buka `database/project_database.sql`, lalu jalankan seluruh skrip (ikon petir / `Ctrl+Shift+Enter`). Skrip ini membuat database `pegadaian`, 9 tabel, dan data contoh.
2. **Pasang library Python.** Dari folder `aplikasi/`:
   ```
   pip install -r requirements.txt
   ```
3. **Jalankan aplikasi.**
   ```
   python pegadaian_app.py
   ```
4. **Hubungkan ke MySQL.** Pada layar koneksi, isi host (`localhost`), port (`3306`), user (`root`), password MySQL Anda, dan nama database (`pegadaian`), lalu klik sambungkan.
5. **Masuk sebagai pegawai.** Pilih pegawai berperan *Penaksir* untuk membuat perjanjian gadai, atau *Kasir* untuk menerima pembayaran.

> Jika langkah 1 dilewati, aplikasi tetap membuat database dan tabel secara otomatis saat pertama kali tersambung.

## Fitur Aplikasi

- Dasbor ringkasan: pinjaman beredar, perjanjian aktif, jatuh tempo
- Pembuatan perjanjian gadai (SBG) dengan beberapa barang jaminan
- Penerimaan pembayaran dengan perhitungan sewa modal otomatis
- Pengelolaan data nasabah, barang, kategori, dan pegawai
- Cetak/simpan SBG dan kwitansi pembayaran

## Catatan

File `koneksi_mysql.json` dibuat otomatis oleh aplikasi untuk menyimpan pengaturan koneksi (termasuk password). File ini **tidak** disertakan di repository.

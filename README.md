# BGAP POS v6.9 — Phone Store Management System

BGAP POS v6 dikembangkan dari basis kode v5. Fokus utama: operasional toko HP, pencatatan unit berdasarkan IMEI, transaksi pembelian/penjualan, saldo hutang/piutang, serta kesiapan distribusi Windows.

## Perubahan v6

- Password akun disimpan menggunakan PBKDF2-HMAC-SHA256 (310.000 iterasi). Akun v5 dengan password lama tetap bisa login; hash otomatis diperbarui setelah login berhasil.
- Password baru minimal 6 karakter.
- Database SQLite dipindahkan ke folder data pengguna: `%APPDATA%\\BGAP-POS\\bgap_pos.db` (Windows) atau `~/.local/share/bgap-pos/bgap_pos.db` (Linux).
- Migrasi otomatis menyalin database v5 dari folder aplikasi jika database pada lokasi data baru belum ada.
- SQLite menggunakan WAL dan busy timeout untuk mengurangi konflik akses.
- Context manager `db.transaction()` menyediakan COMMIT/ROLLBACK atomik.
- Proses penyimpanan pembelian dibungkus transaksi atomik.
- Perhitungan pembayaran sebagian pembelian diperbaiki: kas keluar sebesar pembayaran aktual, hutang bertambah hanya sebesar sisa tagihan.
- Tabel ledger pembayaran hutang/piutang, mutasi kas, dan audit log ditambahkan.
- `src/accounting_service.py` menyediakan API transaksi pembayaran hutang dan penerimaan piutang yang atomik.
- Kolom tambahan data HP: brand, model, RAM, ROM, warna; kolom IMEI 2 dan serial number untuk pengembangan UI berikutnya.

## Menjalankan dari source

```bash
python -m pip install -r requirements.txt
python -m src.main
```

Login instalasi database baru: `admin` / `admin`. Segera ubah password dari menu pengaturan pengguna. Jangan gunakan kredensial default untuk operasional.

## Database MySQL

Ubah `engine = mysql` pada `config.ini`, isi host, port, user, password, dan nama database. Pastikan server MySQL berjalan dan user memiliki izin membuat database/tabel. Untuk penggunaan multi komputer, gunakan server database di jaringan yang stabil dan atur firewall hanya mengizinkan perangkat toko.

## Build Windows

Workflow GitHub Actions di `.github/workflows/build.yml` membangun executable Windows dan mengunggah artifact. Build x86 dan x64 membutuhkan interpreter Python dengan arsitektur yang sesuai. Paket installer Inno Setup tersedia pada `installer/BGAP-POS.iss`.

Catatan kompatibilitas: target Windows 7 perlu diuji pada perangkat/VM Windows 7 32-bit dan 64-bit. Keberhasilan build bukan bukti kompatibilitas penuh OS lama; driver printer, font, dan runtime Windows juga dapat memengaruhi hasil.

## Pengujian

```bash
python -m compileall -q src
python -m unittest discover -s tests -v
```

## Catatan migrasi dan keamanan

- Backup database v5 sebelum upgrade. V6 tidak menghapus database lama.
- Untuk restore, tutup aplikasi terlebih dahulu lalu pulihkan file `bgap_pos.db` ke folder data pengguna.
- Ledger pembayaran baru mencatat pembayaran yang dibuat melalui `AccountingService`. Riwayat pembayaran lama yang sebelumnya hanya mengubah saldo tidak dapat direkonstruksi secara akurat.
- Jangan mengedit database saat aplikasi sedang berjalan.

## Pekerjaan lanjutan v6.1
- Pembayaran hutang/piutang dari menu Hutang & Piutang sekarang memakai ledger `pembayaran_hutang` / `pembayaran_piutang`, mutasi kas, dan audit log melalui transaksi atomik. Riwayat dapat dibuka dari tombol Riwayat Pembayaran.
- Input IMEI saat pembelian mendukung IMEI 1, IMEI 2, dan Serial Number. IMEI 1 menjadi identitas utama yang dipakai untuk pencarian/penjualan.
- Tab Laporan menyediakan Ekspor PDF dan Ekspor Excel berdasarkan tabel laporan yang sedang tampil. Pilih/tampilkan jenis laporan terlebih dahulu sebelum ekspor.
- Instal dependensi terbaru dengan `python -m pip install -r requirements.txt`.


## BGAP POS v6.2 — laporan unit dan garansi

- Ringkasan IMEI diperluas hingga 500 unit dan menampilkan IMEI 1, IMEI 2, Serial Number, status unit, harga jual, tanggal input, serta tanggal akhir garansi.
- Ditambahkan laporan Garansi HP pada tab Laporan. Laporan membagi garansi menjadi Aktif, Segera berakhir (30 hari), dan Kedaluwarsa.
- Laporan garansi dapat diekspor ke PDF atau Excel melalui tombol ekspor yang sudah tersedia.
- Filter laporan garansi menggunakan tanggal sistem dan hanya menampilkan unit yang sudah terjual serta memiliki tanggal akhir garansi.

Catatan: laporan garansi menggunakan nilai `garansi_sampai` yang sudah tersimpan pada data IMEI. Pengisian otomatis tanggal garansi saat penjualan bergantung pada alur penjualan dan perlu diverifikasi pada transaksi toko sebelum dipakai sebagai dasar klaim garansi.


## BGAP POS v6.3 — biaya operasional dan indikator stok

- Menu Transaksi > Biaya Operasional untuk mencatat pengeluaran toko berdasarkan kategori, keterangan, nominal, akun kas/bank, metode, dan referensi.
- Setiap biaya tersimpan pada tabel `biaya_operasional`, mengurangi saldo akun kas/bank, membuat mutasi kas keluar, dan mencatat audit log dalam satu transaksi database atomik.
- Riwayat biaya dapat difilter berdasarkan tanggal dan menampilkan total biaya pada periode tersebut.
- Dashboard menampilkan jumlah barang yang stoknya sama dengan atau di bawah stok minimal.
- Tabel `biaya_operasional` dibuat otomatis saat aplikasi dimulai; data transaksi lama tidak dihapus.

Catatan: laporan laba bersih menyeluruh yang menggabungkan HPP, retur, biaya operasional, pajak, dan biaya pembayaran belum dinyatakan selesai pada versi ini. Menu biaya saat ini mencatat biaya dan mutasi kas, tetapi belum menjadi modul akuntansi penuh.

## BGAP POS v6.4

- Laporan Laba Bersih dan Arus Kas tersedia pada tab Laporan.
- Dashboard menampilkan tren penjualan 7 hari.
- Struk dapat dicetak pada printer thermal 58 mm atau 80 mm melalui dialog printer.
- Scanner barcode/IMEI USB yang bertipe keyboard-wedge dapat digunakan di kolom Scan IMEI / Barcode / Cari Barang; pastikan scanner mengirim Enter setelah kode.
- Peran admin/kasir/gudang membatasi akses menu. Uji akun setiap peran sebelum operasional.
- Laba bersih operasional dihitung sebagai penjualan bersih setelah retur dikurangi HPP setelah retur dan biaya operasional. Pajak, penyusutan, dan beban non-operasional belum termasuk.
- Arus kas memakai kas_mutasi. Data historis sebelum mutasi penjualan diaktifkan perlu direkonsiliasi manual.

## BGAP POS v6.5 — unit HP, PO, opname, klaim garansi, dan fondasi sinkronisasi

### Fitur backend/service yang ditambahkan

- `src/phone_store_service.py` menyediakan API bisnis untuk mendaftarkan unit fisik per IMEI, menyimpan IMEI 2/serial number, modal per unit, supplier, dan masa garansi.
- Riwayat perubahan modal disimpan pada `unit_cost_history`; laporan `profit_per_phone()` menghitung harga jual dikurangi modal unit yang tersimpan.
- Purchase Order mendukung status `draft`, `approved`, `partially_received`, `received`, dan `cancelled`, termasuk penerimaan bertahap dan validasi IMEI untuk barang serial.
- Stock opname mendukung pembukaan sesi, input hitung fisik, penutupan, penyesuaian stok barang, dan catatan pada `stok_history`.
- Klaim garansi mendukung nomor klaim, jenis garansi, keluhan, supplier, status proses, hasil, biaya, dan pemulihan status unit sebelumnya.
- Semua operasi utama menggunakan transaksi database dan mencatat event sinkronisasi untuk service yang sudah dihubungkan.
- Tabel `sync_outbox` dan `sync_device` disiapkan sebagai fondasi sinkronisasi desktop/server/Android.

### Batasan UI dan akuntansi yang perlu diketahui

- Pada v6.5 ini fungsi-fungsi baru tersedia sebagai **service/backend API** di `src/phone_store_service.py`; form CRUD lengkap untuk PO, stock opname, klaim garansi, dan riwayat modal masih dalam tahap pengembangan UI. Tombol Operasional Unit HP pada aplikasi menjelaskan status modul ini.
- Penerimaan PO mencatat stok/unit dan modal unit, tetapi belum otomatis membuat faktur pembelian, hutang supplier, atau mutasi kas. Proses finansial tetap harus dicatat melalui modul pembelian sampai integrasi PO-ke-pembelian diselesaikan.
- Stock opname menyesuaikan kuantitas stok barang; rekonsiliasi serial/IMEI satu per satu masih perlu diselesaikan pada UI lanjutan.
- Laporan keuntungan per unit bergantung pada `unit_cost` yang sudah tercatat. Untuk unit lama yang belum memiliki modal per unit, lengkapi riwayat modal sebelum memakai laporan untuk keputusan keuangan.

### Sinkronisasi Android — sedang tahap pengembangan

Baca [`docs/ANDROID_SYNC_DEVELOPMENT.md`](docs/ANDROID_SYNC_DEVELOPMENT.md). Pada v6.5 baru tersedia tabel antrean event (`sync_outbox`), tabel perangkat (`sync_device`), dan helper antrean pada service tertentu. REST API, worker sinkronisasi, aplikasi Android, autentikasi perangkat, penyelesaian konflik, serta uji offline-online **belum tersedia**. Jangan menganggap Android sudah dapat terhubung.

Arsitektur yang direncanakan menggunakan MySQL pusat + HTTPS REST API. Android tidak boleh mengakses file SQLite atau MySQL secara langsung.

### Build dan pengujian Windows

- GitHub Actions membangun paket x86 dan x64 dengan Python 3.8.10 dan Inno Setup. Hasil build adalah artefak installer; ini tidak otomatis membuktikan kompatibilitas pada semua versi Windows.
- Windows 10/11 perlu diuji pada mesin/VM target. Windows 7 juga belum dinyatakan kompatibel: perlu pengujian khusus pada Windows 7 SP1 x86/x64, termasuk runtime, Qt/PyQt, printer, scanner, dan installer.
- Lingkungan pengembangan saat pembuatan v6.5 adalah Linux; tidak dilakukan pengujian langsung pada Windows 7/10/11.

### Tes v6.5

```bash
python -m compileall -q src tests
python -m unittest discover -s tests -v
```

Tes otomatis mencakup registrasi unit dan riwayat modal, laba per unit, PO dan penerimaan IMEI, stock opname, klaim garansi, serta antrean sinkronisasi. Tes ini bukan pengganti UAT toko atau pengujian installer Windows.


## BGAP POS v6.6 — UI operasional dan REST API Android tahap awal

### UI Desktop
- Menu Operasional Unit HP kini membuka form desktop dengan tab Purchase Order, Stock Opname, Klaim Garansi, dan Laba per Unit.
- PO: buat draft satu item, setujui PO, terima barang non-serial berdasarkan qty, atau terima unit serial dengan input IMEI 1/IMEI 2/Serial Number per unit.
- Stock opname: mulai sesi, pilih barang, masukkan stok fisik dan opsional IMEI, lalu tutup sesi untuk menerapkan penyesuaian stok.
- Klaim garansi: buat klaim berdasarkan IMEI dan ubah status proses.
- Laba per unit: tampilkan rincian modal, harga jual, dan laba berdasarkan data modal unit tersimpan.
- Akses menu operasional dibatasi untuk admin dan gudang.

### REST API Android (prototipe)
- `src/sync_api.py` menyediakan health, pencarian katalog, lookup IMEI/serial, pull event outbox, ACK prototipe, input stock opname mobile, dan pembuatan klaim garansi mobile.
- Jalankan `python run_sync_server.py` setelah memasang requirements dan mengatur `BGAP_SYNC_API_TOKEN`.
- Detail endpoint, header, payload, arsitektur, serta batasan tersedia di `docs/ANDROID_SYNC_DEVELOPMENT.md`.
- API ini belum merupakan sinkronisasi dua arah penuh. Belum tersedia APK, antrean offline Android, ACK per-device, idempotency, conflict resolution, dan seluruh modul desktop belum menerbitkan event outbox.
- Untuk multi komputer gunakan MySQL pusat melalui HTTPS; jangan membuka SQLite lokal atau MySQL langsung ke Android.

### Catatan UI dan transaksi
- Penerimaan PO masih mencatat stok/unit dan modal unit, belum otomatis membuat faktur pembelian, hutang supplier, dan mutasi kas.
- Stock opname tahap ini merekonsiliasi kuantitas barang; pencocokan IMEI satu per satu dan pembatasan perubahan stok ketika opname berlangsung masih perlu ditingkatkan.
- Penerimaan PO multi-detail dapat dilakukan dengan memilih satu baris detail per proses.

### Build dan validasi v6.6
- `requirements.txt` menambahkan Flask untuk REST API. Desktop tetap dijalankan melalui `python -m src.main`; API melalui `python run_sync_server.py`.
- Tes otomatis dan compile dijalankan dengan perintah pada bagian Pengujian. UI PyQt dan endpoint Flask belum diuji interaktif di lingkungan build ini bila dependensinya tidak tersedia.
- Installer Windows 7/10/11 tetap memerlukan uji langsung pada OS/VM masing-masing. Build installer bukan bukti kompatibilitas runtime.

## Android (Preview v6.7)

Project Android native berada di folder `android/`. Lihat `android/README.md` untuk status implementasi dan batasannya. Versi ini merupakan fondasi awal, bukan aplikasi Android operasional penuh.


## v6.7 — GitHub Actions Windows + Android Preview

Workflow CI menyiapkan build Windows x86/x64 dan Android debug/release APK dalam satu kali eksekusi. Lihat `GITHUB-ACTIONS-BUILD-v6.7.md`. APK release belum ditandatangani; aplikasi Android masih preview dan belum memiliki seluruh modul operasional.


## Android foundation v6.7.1

Fondasi Android mencakup Jetpack Compose Navigation, AppViewModel, pengaturan URL server dan token terenkripsi dengan Android Keystore, penerimaan hasil scanner di MainActivity, indikator status endpoint health, serta theme/icon/strings/resources. Lihat `android/README.md` untuk detail build dan batasan. Modul transaksi Android masih berupa halaman awal dan belum setara desktop.


## v6.8 — Android Operasional & API v2 (fondasi)

- Urutan navigasi Android dipusatkan pada Login, Dashboard, Data Barang, Unit HP/IMEI, Scan Barcode, Penjualan, Pelanggan, Kas & Bank, dan Status Sinkronisasi.
- API v2 menambahkan login akun Desktop, token bearer unik per perangkat, dashboard, CRUD dasar barang/pelanggan, lookup IMEI, penjualan atomik, mutasi kas atomik, audit log, validasi payload, rate limit proses, idempotency key, ACK per perangkat, dan cursor event.
- WorkManager memakai unique work per operasi, koneksi jaringan sebagai constraint, exponential backoff, retry count maksimum lima, dan status antrean lokal Room.
- Cursor `after_id` disimpan lokal; ACK dicatat per device pada server. Payload event belum diterapkan ke entitas Room, jadi sinkronisasi dua arah belum lengkap.
- Android cleartext traffic dimatikan; network security config hanya mempercayai sertifikat sistem. Server wajib HTTPS.
- Release build mengaktifkan R8/ProGuard dan membaca signing secrets dari environment/GitHub Actions. Tanpa keystore secrets, APK release tidak ditandatangani.
- GitHub Actions menyiapkan instrumented UI tests pada Android API 23, 24, 26, 28, 29, 30, 31, 33, 34, dan 35. Ini belum menggantikan pengujian fisik scanner.
- Lihat `docs/ANDROID-RELEASE-CHECKLIST-v6.9.md` untuk batasan, secrets, dan checklist QA.


## v6.9 — Android Operations Expansion

Pembaruan pada paket v6.9:
- Android memiliki form tambah barang dan pelanggan.
- Android memiliki form mutasi kas/bank, pembelian barang satu baris, dan biaya operasional.
- Backend API v2 menambah daftar supplier, pembelian atomik dengan stok/IMEI/hutang/pembayaran, dan biaya operasional atomik.
- Sinkronisasi Android menyimpan event ke tabel inbox lokal sebelum mengirim ACK dan memajukan cursor.
- GitHub Actions menyiapkan artefak Windows x86/x64, APK Android debug/release, emulator UI test, dan source ZIP.

Batasan penting: v6.9 belum menyelesaikan seluruh paritas Desktop. Edit/hapus form Android, pembayaran hutang/piutang, penjualan kredit/parsial, retur, PO, garansi, opname, dan laporan Android masih perlu integrasi UI/API lebih lanjut. Event inbox disimpan lokal tetapi belum diterapkan otomatis menjadi tabel bisnis Android. APK Release tanpa GitHub Secrets keystore akan unsigned. Build GitHub Actions dan uji perangkat nyata harus dilakukan sebelum dipakai produksi.

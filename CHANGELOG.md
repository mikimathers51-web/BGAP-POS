# Changelog BGAP POS

## v6.0.0
- Password hashing PBKDF2 dan upgrade otomatis dari password v5.
- Database pengguna dipindahkan ke direktori data pengguna dengan migrasi database lama.
- Transaksi database atomik untuk proses pembelian.
- Pembayaran sebagian pembelian memperhitungkan nilai bayar dan sisa hutang secara terpisah.
- Ledger pembayaran hutang/piutang, mutasi kas, audit log, dan AccountingService.
- Kolom metadata perangkat HP serta IMEI2/serial number ditambahkan melalui migrasi non-destruktif.
- Workflow build Windows x86/x64 dan installer Inno Setup disiapkan.

## BGAP POS v6.1 — penyelesaian pekerjaan lanjutan
- Form pembayaran hutang/piutang kini menggunakan AccountingService sehingga saldo, ledger pembayaran, mutasi kas, dan audit log dicatat dalam satu transaksi.
- Ditambahkan tampilan riwayat pembayaran hutang dan piutang.
- Input unit pembelian mendukung IMEI 1, IMEI 2, dan Serial Number; proses simpan pembelian menuliskan ketiganya.
- Ditambahkan ekspor laporan aktif ke PDF dan Excel (XLSX).
- Ditambahkan dependensi openpyxl dan reportlab untuk ekspor.


## BGAP POS v6.2
- Laporan Ringkasan IMEI menampilkan IMEI 1/2, Serial Number, harga jual, status, dan tanggal garansi.
- Ditambahkan laporan Garansi HP: Aktif, Segera berakhir dalam 30 hari, dan Kedaluwarsa.
- Laporan garansi mengikuti mesin database SQLite/MySQL dan mendukung ekspor PDF/Excel dari tabel laporan.


## v6.3
- Added operational expense entry with category, description, amount, cash/bank account, payment method, and reference.
- Expense creation atomically records the expense, cash outflow, and audit log.
- Added date-filtered expense history and period total.
- Added low-stock indicator to the dashboard.
- Added automated tests for expense validation and ledger writes.

## BGAP POS v6.4 — laporan keuangan, grafik, akses dan struk thermal
- Laporan laba bersih periode: penjualan bersih setelah retur dikurangi HPP setelah retur dan biaya operasional. Definisi ini merupakan laba bersih operasional sederhana; pajak, penyusutan, dan biaya non-operasional belum dihitung.
- Laporan arus kas berdasarkan tabel kas_mutasi, termasuk penerimaan penjualan baru, pembayaran pembelian, pembayaran hutang/piutang, dan biaya operasional.
- Penerimaan penjualan (tunai/transfer/QRIS/debit atau DP kredit) kini otomatis dicatat sebagai kas masuk pada transaksi penjualan baru.
- Dashboard menampilkan grafik batang penjualan 7 hari terakhir tanpa dependensi QtCharts.
- Cetak struk menyediakan pilihan ukuran kertas thermal 58 mm dan 80 mm melalui dialog printer Windows.
- Hak akses antarmuka: admin penuh; kasir dibatasi dari pembelian, master barang/supplier, biaya dan pengaturan; gudang tidak dapat membuka transaksi kasir dan laporan keuangan. Handler pengaturan/biaya/pembelian juga memeriksa peran.
- Pemindaian barcode/IMEI sudah tersedia di kolom pencarian kasir pada v6.3; v6.4 mempertahankan alur keyboard-wedge (scanner bertindak seperti keyboard dan mengakhiri input dengan Enter).
- Tracking garansi otomatis tetap menggunakan tanggal garansi per IMEI yang dihitung dari garansi bulan barang ketika transaksi penjualan disimpan.
- Workflow GitHub Actions dan installer diberi versi 6.4, dengan build Windows x86/x64.

Catatan: arus kas menampilkan mutasi yang tercatat sejak fitur mutasi tersedia. Transaksi penjualan historis sebelum v6.4 tidak otomatis direkonstruksi ke kas_mutasi; lakukan rekonsiliasi saldo awal. Kompatibilitas Windows 7 dan printer thermal harus diuji pada perangkat target. Build x86/x64 disiapkan oleh GitHub Actions, belum dianggap tervalidasi sebelum workflow selesai.

## v6.5.0
- Added phone-unit service APIs with IMEI 1/2, serial number, unit-level cost and cost history.
- Added per-unit phone profit report.
- Added purchase-order lifecycle and partial receipt, including IMEI registration for serialized items.
- Added stock-opname sessions and stock adjustment history.
- Added warranty claim lifecycle and restoration of the unit's previous status.
- Added sync outbox/device registry foundation and Android integration development document.
- Added 4 automated service tests. Full forms/UI and Android REST sync remain in development.
- Updated Windows build artifacts and installer version to 6.5.0.


## v6.6 — UI Operasional & Android API (Development)
- Menambahkan dialog desktop operasional HP: PO, penerimaan PO serial/non-serial, stock opname, klaim garansi, dan laporan laba per unit.
- Mengganti informasi placeholder operasional HP dengan dialog yang dapat digunakan oleh admin/gudang.
- Menambahkan REST API prototipe untuk katalog, lookup unit, pull outbox, ACK awal, stock opname mobile, dan klaim garansi mobile.
- Menambahkan entry point `run_sync_server.py`, dependency Flask, dan dokumentasi pengembangan Android.
- Status sinkronisasi Android tetap DEVELOPMENT; belum ada APK, sinkronisasi dua arah penuh, offline queue, ACK per-device, atau conflict resolution.

## v6.7.0-android-preview
- Menambahkan project Android native Kotlin/Jetpack Compose.
- Menambahkan menu modul operasional desktop sebagai kerangka navigasi Android.
- Menambahkan fondasi scanner kamera CameraX + ML Kit.
- Menambahkan API client Retrofit dan local pending-operation database Room.
- Catatan: ini preview fondasi Android, belum semua form bisnis/API/sinkronisasi selesai dan belum menjadi APK produksi.


## v6.7 — GitHub Actions Windows + Android Preview
- Workflow build dipisah menjadi job Windows x86/x64 dan Android APK.
- Menambahkan build APK debug dan release melalui Gradle 8.9/JDK 17/SDK 35.
- Menambahkan panduan upload repository dan pengambilan artifact.
- Memperbarui versi installer ke 6.7.0.
- APK release belum ditandatangani; Android tetap berstatus preview.

## v6.7.1 — Android foundation
- Added Jetpack Compose Navigation routes for home, server settings, and module landing pages.
- Added AppViewModel with observable UI state and health-check handling.
- Added encrypted server/token/device settings backed by Android Keystore.
- Connected CameraX/ML Kit scan result to MainActivity using Activity Result API.
- Added server health status display and manual re-check.
- Added Material 3 theme, color/style/string resources, and adaptive/fallback launcher icons.
- Clarified that business module screens and complete transaction APIs remain future work.


## v6.8.0 — Android Operasional & Sync API v2 Foundation
- Reordered Android navigation around login, dashboard, items, IMEI lookup, barcode scan, sales, customers, cash/bank and sync status.
- Added user login and random per-device bearer tokens stored hashed on server.
- Added API v2 dashboard, item/customer CRUD foundations, IMEI lookup, atomic sales and cash mutations.
- Added per-device ACK ledger, event cursor support, API audit log, payload validation, rate limiting and idempotency key enforcement for write operations.
- Added Room queue metadata, unique WorkManager work per operation, network constraints, exponential backoff and bounded retry count.
- Disabled Android cleartext traffic and added network security config, release R8/ProGuard and GitHub Secrets-based signing support.
- Added Android unit/UI test scaffolding and emulator matrix for Android API 23–35 representative OS versions.
- Known limitations: Android sales cart/checkout UI and several desktop modules remain unfinished; event payloads are not yet applied to Room; offline queue currently handles create operations for selected modules only; physical scanner tests not run.


## v6.9.0 — Android Operations Expansion
- Added Android create-item and create-customer forms.
- Added Android cash mutation, purchase entry, and operating-expense forms.
- Added API v2 supplier listing, atomic purchase posting (stock, IMEI, supplier debt, cash payment), and atomic operating-expense posting.
- Added local Room sync inbox persistence before per-device ACK/cursor advancement.
- Added source ZIP artifact job to GitHub Actions; versioned Windows/Android artifacts to v6.9.
- Remaining Android parity work is documented in `docs/V6.9-STATUS.md`.

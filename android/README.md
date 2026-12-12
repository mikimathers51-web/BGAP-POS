# BGAP POS Android — v6.9 Android Operations Expansion

Klien native Android berbasis Kotlin, Jetpack Compose, Retrofit, Room, CameraX/ML Kit dan WorkManager. Ini merupakan fondasi operasional terhubung ke Desktop, bukan pengganti penuh semua modul Desktop.

## GitHub Actions

Workflow membangun Windows x86/x64 dan APK Android debug/release. Gradle 8.9 dipasang pada runner GitHub, jadi wrapper lokal tidak dibutuhkan oleh workflow. Artifact Windows dan Android dapat diunduh dari run Actions.

## Urutan modul Android

1. Login akun Desktop.
2. Dashboard dan status health.
3. Data Barang (daftar/cari; API create/update/delete tersedia).
4. Unit HP / IMEI lookup.
5. Scan Barcode kamera.
6. Penjualan (keranjang dan checkout tunai dasar tersedia; kredit/parsial belum).
7. Pelanggan (daftar; API create/update/delete tersedia).
8. Kas & Bank (daftar akun; API mutasi tersedia).
9. Status Sinkronisasi.

Menu Pembelian, PO, Retur, Supplier, Hutang/Piutang, Garansi, Pengeluaran, Laporan dan Pengguna masih memerlukan layar dan endpoint masing-masing.

## Keamanan dan sinkronisasi

- Login memakai akun kasir Desktop; server menerbitkan token acak unik per perangkat dengan masa berlaku 30 hari dan menyimpan hash token, bukan token mentah.
- Token Android dan ID perangkat disimpan melalui EncryptedSharedPreferences/Android Keystore.
- Cleartext traffic dinonaktifkan; network security config hanya mempercayai sertifikat CA sistem. Gunakan HTTPS dengan sertifikat valid.
- WorkManager: unique work per operasi, constraint koneksi, exponential backoff, maksimum lima retry, retry count dan idempotency key.
- Room menyimpan antrean operasi dan cursor `after_id`; backend menyimpan ACK per perangkat, idempotency ledger dan audit log API.
- Rate limiting proses API v2 masih sederhana; deployment produksi perlu reverse proxy/WAF dan WSGI server. Jangan expose Flask development server langsung ke internet.
- Sinkronisasi event belum menerapkan payload server ke entitas Room; sinkronisasi dua arah belum lengkap.

## Signing APK release

Tambahkan GitHub Actions Secrets berikut:

- `BGAP_KEYSTORE_BASE64`
- `BGAP_KEYSTORE_PASSWORD`
- `BGAP_KEY_ALIAS`
- `BGAP_KEY_PASSWORD`

Tanpa secrets tersebut, APK release dibangun tanpa tanda tangan produksi. Backup keystore secara aman; jangan commit ke repository. R8/ProGuard aktif pada release.

## QA Android 6–15

Workflow menyiapkan instrumented UI test pada Android API 23, 24, 26, 28, 29, 30, 31, 33, 34 dan 35. Ini adalah emulator test, bukan validasi perangkat fisik. Uji scanner manual pada cahaya rendah, glare, barcode rusak/faded, berbagai sudut, QR/EAN/Code 128 dan Bluetooth HID masih wajib dilakukan. Checklist lengkap: `../docs/ANDROID-RELEASE-CHECKLIST-v6.9.md`.


## v6.9 additions
Android now includes create-item and create-customer forms, cash/bank mutations, one-line purchase entry (including a single serial unit IMEI), and operating-expense entry. These are backed by API v2 endpoints. The local sync inbox stores received events before ACK and cursor advancement.

Not yet full Desktop parity: editing/deleting records, multi-line and PO purchase flows, supplier CRUD, sales credit/partial payment, receivable/payable settlements, returns, warranty, stock-opname UI, and reports remain incomplete. Do not treat the app as production-complete until these modules and physical-device tests are complete.

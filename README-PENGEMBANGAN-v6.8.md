# BGAP POS v6.8 — Android Operational Foundation

## Prioritas navigasi

1. Login menggunakan akun kasir Desktop.
2. Dashboard dan status server.
3. Data Barang: daftar dan pencarian; API create/update/delete tersedia.
4. Unit HP / IMEI lookup.
5. Scan Barcode melalui CameraX + ML Kit.
6. Penjualan: cart dan checkout tunai dasar, stok dan IMEI diperbarui atomik di server.
7. Pelanggan: daftar; API CRUD dasar.
8. Kas & Bank: daftar akun; API mutasi masuk/keluar.
9. Status Sinkronisasi.

## WorkManager dan offline queue

- Satu unique WorkManager job untuk setiap operation ID.
- Hanya berjalan ketika jaringan tersedia.
- Exponential backoff mulai 30 detik.
- Maksimum lima percobaan; retry count, last error dan status disimpan di Room.
- Idempotency key stabil untuk satu operasi, dikirim ke backend pada setiap retry.
- Status `pending`, `retrying`, `synced`, `failed` ditampilkan di halaman sinkronisasi.
- Cursor `after_id` disimpan di tabel Room `sync_cursor`.
- Migrasi Room 1 ke 2 mempertahankan antrean lokal yang sudah ada.

## Backend API v2

- Login user Desktop dan token unik per device, disimpan dalam bentuk hash SHA-256 dengan masa berlaku 30 hari.
- Token dapat dicabut melalui logout; login ulang perangkat mencabut token sebelumnya.
- Role checks berdasarkan role akun Desktop.
- API v2 untuk dashboard, barang, lookup IMEI, pelanggan, kas/bank, penjualan, sync events dan ACK.
- Penjualan memvalidasi stok, kas, pelanggan, IMEI/serial; menyimpan invoice/detail, mengurangi stok, mengubah status unit, menulis stok history dan mutasi kas dalam transaksi atomik.
- Write endpoints menggunakan idempotency key; audit log dan rate limit dasar diterapkan.
- ACK disimpan per device dan event.

## Keamanan dan CI

- Cleartext HTTP dimatikan di manifest dan network security config.
- Server Android harus menggunakan HTTPS dengan sertifikat yang dipercaya Android.
- Token perangkat disimpan melalui Android Keystore-backed EncryptedSharedPreferences.
- Release build mengaktifkan R8/ProGuard.
- Signing APK release menggunakan GitHub Actions Secrets `BGAP_KEYSTORE_BASE64`, `BGAP_KEYSTORE_PASSWORD`, `BGAP_KEY_ALIAS`, `BGAP_KEY_PASSWORD`.
- Workflow membangun Windows x86/x64, APK debug/release, unit tests, dan UI tests emulator pada API 23,24,26,28,29,30,31,33,34,35.

## Batasan yang masih terbuka

- UI Android belum setara seluruh Desktop. Form lengkap Data Barang/Pelanggan, pembelian, supplier, PO, retur, hutang/piutang, garansi, biaya dan laporan belum selesai.
- Penjualan Android saat ini hanya checkout tunai/lunas; kredit, pembayaran sebagian, retur penjualan, multi-payment dan printer struk belum diaktifkan.
- Offline queue baru mengizinkan operasi create terpilih (barang/pelanggan/kas); offline sales dan conflict resolution belum diaktifkan.
- Cursor dan ACK sudah tersimpan, tetapi event payload dari server belum diterapkan ke tabel bisnis Room. Sinkronisasi dua arah belum selesai.
- Rate limiter saat ini process-local; produksi memerlukan rate limit reverse proxy/WAF dan WSGI server. Flask development server tidak boleh dibuka langsung ke internet.
- Tidak ada build Gradle/Android SDK yang dijalankan di lingkungan penyusunan ZIP ini. GitHub Actions harus dijalankan untuk verifikasi build nyata.
- Tidak ada uji fisik Android 6–15 atau uji scanner cahaya rendah/barcode rusak yang dilakukan di sini; checklist manual tersedia di `docs/ANDROID-RELEASE-CHECKLIST-v6.8.md`.

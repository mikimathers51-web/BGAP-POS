# BGAP POS Android — Release & QA Checklist v6.9

## Implemented in v6.9 package
- Login akun Desktop melalui API v2; token unik per perangkat dan masa berlaku terbatas.
- Dashboard dan health check.
- Pencarian/daftar barang, form tambah barang, endpoint update/delete barang.
- Scanner CameraX + ML Kit dan lookup IMEI/serial.
- Keranjang penjualan dan checkout tunai/lunas atomik dengan idempotency key.
- Daftar/form tambah pelanggan; endpoint update/delete tersedia.
- Daftar kas/bank dan mutasi kas atomik.
- Daftar supplier, pembelian satu baris atomik (stok, IMEI, pembayaran kas, hutang supplier).
- Biaya operasional atomik dengan mutasi kas dan audit log.
- WorkManager unique work per operation, exponential backoff, retry counter, idempotency key.
- Room pending queue, sync inbox, cursor after_id, per-device ACK.
- Android cleartext dimatikan, network security config, token terenkripsi Android Keystore, R8/ProGuard.
- GitHub Actions build Windows x86/x64, APK debug/release, emulator UI tests, source ZIP.

## Still incomplete — do not mark production-ready
- Android item/customer edit and delete screens.
- Supplier CRUD screens.
- Sales credit/partial payment and debt/receivable settlement.
- Multi-line purchase, purchase order lifecycle UI, returns, stock opname and warranty screens.
- Complete Android reports and PDF/Excel export.
- Applying sync inbox events automatically to local business tables; inbox persistence and ACK are implemented, but full bidirectional data reconciliation is not.
- Offline sale/purchase/expense coverage and conflict resolution for every business module.
- Persistent/shared rate limiting for multi-worker production deployment.

## GitHub Actions signing secrets
- `BGAP_KEYSTORE_BASE64`
- `BGAP_KEYSTORE_PASSWORD`
- `BGAP_KEY_ALIAS`
- `BGAP_KEY_PASSWORD`

Without these secrets, the Release APK artifact is unsigned. Keep a secure backup of the production keystore.

## Emulator and physical-device QA
The workflow runs emulator instrumentation on API 23, 24, 26, 28, 29, 30, 31, 33, 34 and 35. This spans Android 6 through Android 15, but does not replace physical device testing.

Manual scanner tests must cover QR, EAN-13, EAN-8, Code 128, Code 39, low light, glare, reflective packaging, oblique angles, damaged/faded barcodes, fast repeated scans, long IMEI strings, camera permission denial, app background/foreground and Bluetooth HID scanner.

## Deployment security
- HTTPS certificate must chain to a trusted Android system root.
- Put API behind WSGI + HTTPS reverse proxy; never expose Flask development server directly.
- Use VPN/firewall restrictions, strong user passwords, token revocation, database backup and restore tests.
- Configure reverse-proxy rate limiting; API's in-process limiter is not shared across workers.

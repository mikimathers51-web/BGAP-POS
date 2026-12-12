# BGAP POS Android Sync — v6.9 Development Status

**Status: Android operational foundation. Belum setara penuh Desktop dan belum divalidasi melalui build/QA fisik.**

## Arsitektur

```text
BGAP POS Desktop ─┐
                  ├── HTTPS REST API v2 ── Database pusat
BGAP POS Android ─┘
```

Android tidak boleh membuka file SQLite atau koneksi MySQL langsung. Android memakai HTTPS API. Gunakan reverse proxy TLS dan WSGI server; jangan membuka Flask development server langsung ke internet.

## API v2 authentication

`POST /api/v2/auth/login` dengan header `X-BGAP-Device: <stable-device-uuid>`:

```json
{"username":"kasir1","password":"password-akun-desktop"}
```

Login mengeluarkan token acak unik per perangkat dengan masa berlaku 30 hari. Server menyimpan hash SHA-256 token. Login ulang perangkat mencabut token lamanya. Logout melalui `POST /api/v2/auth/logout` mencabut token aktif.

Untuk endpoint terproteksi kirim:

```http
Authorization: Bearer <device_token>
X-BGAP-Device: <stable-device-uuid>
Idempotency-Key: <unique-key-for-write-operation>
```

Idempotency header diwajibkan pada write endpoint yang mendukung replay protection. API v2 memeriksa status aktif dan role akun Desktop.

## Endpoint v2 yang tersedia

| Method | Endpoint | Keterangan |
|---|---|---|
| POST | `/api/v2/auth/login` | Login akun kasir Desktop dan token per-device |
| POST | `/api/v2/auth/logout` | Cabut token perangkat |
| GET | `/api/v2/dashboard` | Ringkasan stok dan penjualan hari ini |
| GET/POST | `/api/v2/items` | Cari/daftar dan tambah barang |
| PUT/DELETE | `/api/v2/items/<id>` | Ubah/hapus barang dengan pembatasan riwayat |
| GET | `/api/v2/units/lookup?code=` | Lookup IMEI 1/2 atau serial |
| GET/POST | `/api/v2/customers` | Cari/daftar dan tambah pelanggan |
| PUT/DELETE | `/api/v2/customers/<id>` | Ubah/hapus pelanggan dengan pembatasan riwayat |
| GET | `/api/v2/cash` | Daftar kas/bank |
| POST | `/api/v2/cash/mutations` | Mutasi kas masuk/keluar atomik |
| POST | `/api/v2/sales` | Penjualan tunai/lunas atomik; stok, IMEI, stok history, dan kas diperbarui dalam satu transaksi |
| GET | `/api/v2/sync/events?after_id=&limit=` | Ambil event outbox |
| POST | `/api/v2/sync/ack` | Simpan ACK per perangkat/event |
| POST | `/api/v2/sync/operations` | Operasi offline create terpilih: barang, pelanggan, kas |

Role saat ini: barang admin/gudang; penjualan dan pelanggan admin/kasir; mutasi kas admin. Sesuaikan matriks ini sebelum produksi. Penjualan kredit/parsial belum didukung endpoint Android ini.

## WorkManager dan antrean offline

- Satu unique work per operation ID (`ExistingWorkPolicy.KEEP`).
- Constraint jaringan tersambung.
- Exponential backoff mulai 30 detik.
- Retry count maksimum lima, last error dan status tersimpan di Room.
- Idempotency key stabil per operasi.
- Status `pending`, `retrying`, `synced`, `failed` ditampilkan di halaman status sinkronisasi.
- Cursor `after_id` disimpan pada tabel Room; ACK disimpan per perangkat di server.
- Migrasi Room 1 ke 2 mempertahankan antrean yang sudah ada.

**Batasan:** event yang ditarik dan di-ACK belum diterapkan ke tabel bisnis Room. Sinkronisasi dua arah penuh belum selesai. Offline queue hanya menerima operasi create terpilih; offline sales, update/delete offline, conflict resolution dan merge belum diaktifkan.

## Keamanan

- Android cleartext traffic dinonaktifkan dan network security config hanya mempercayai sertifikat sistem.
- URL server harus HTTPS dengan sertifikat valid.
- Token dan ID perangkat disimpan melalui Android Keystore-backed EncryptedSharedPreferences.
- Backend v2 memiliki validasi payload, rate limit per proses, idempotency ledger, audit log API, token hash dan revocation.
- Rate limiter process-local bukan pengganti rate limit reverse proxy/WAF. Gunakan firewall, TLS, WSGI server, backup, dan monitoring.

## API v1 legacy

Endpoint `/api/v1` dipertahankan untuk kompatibilitas prototipe lama. V1 menggunakan token bersama `BGAP_SYNC_API_TOKEN`; jangan jadikan itu metode login Android produksi. Gunakan API v2 device token.

## QA dan rilis

GitHub Actions menyiapkan unit/UI test dan emulator matrix API 23–35 yang mewakili Android 6–15. Uji fisik scanner pada cahaya rendah, glare, sudut miring, barcode rusak/faded, QR/EAN/Code 128 dan Bluetooth HID masih wajib. Belum ada uji perangkat fisik yang dilakukan saat paket sumber disusun.

Lihat `docs/ANDROID-RELEASE-CHECKLIST-v6.9.md` untuk signing secrets, daftar QA dan keterbatasan modul Android.


## v6.9 operational endpoints
API v2 now adds `GET /api/v2/suppliers`, `POST /api/v2/purchases`, and `POST /api/v2/expenses`. Purchase posting is atomic across purchase header/detail, stock, serial IMEI registration, cash payment and supplier debt. Expense posting is atomic across expense, cash balance, cash movement and audit log. Mobile transaction events are written to `sync_outbox`.

Android v6.9 adds create-item/customer, cash mutation, one-line purchase and operating-expense forms. This is still not full Desktop parity; see `docs/V6.9-STATUS.md`.

## Contoh payload transaksi Android v6.9

Pembelian satu baris:
```json
{
  "supplier_id": 3,
  "items": [{"barang_id": 12, "qty": 1, "harga": 1750000, "units": [{"imei": "123456789012345"}]}],
  "dibayar": 1000000,
  "kas_id": 1
}
```
Kirim ke `POST /api/v2/purchases` dengan bearer token perangkat dan header `Idempotency-Key`. Untuk barang non-serial, properti `units` dapat dihilangkan. Untuk barang serial, jumlah objek `units` harus sama dengan qty.

Biaya operasional:
```json
{"kategori":"Operasional","keterangan":"Biaya listrik","jumlah":25000,"kas_id":1}
```
Kirim ke `POST /api/v2/expenses` dengan header `Idempotency-Key`. Endpoint ini memerlukan role admin.

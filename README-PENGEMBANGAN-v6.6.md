# BGAP POS v6.6 — Tahap Lanjutan

## Yang berubah

1. **UI operasional desktop**: Purchase Order, penerimaan barang/IMEI, Stock Opname, Klaim Garansi, dan Laba per Unit sekarang memiliki form.
2. **PO**: buat draft, setujui, dan terima barang bertahap. Unit serial meminta IMEI 1, IMEI 2, dan Serial Number.
3. **Stock opname**: buat sesi, masukkan hitungan barang, lalu tutup sesi untuk menyesuaikan stok.
4. **Klaim garansi**: daftar klaim berdasarkan IMEI dan ubah status proses.
5. **REST API Android prototipe**: endpoint katalog, pencarian IMEI, event outbox, input stock opname dan klaim garansi.
6. **Dokumentasi Android**: `docs/ANDROID_SYNC_DEVELOPMENT.md` berisi cara menjalankan API, header, endpoint, contoh payload, batasan dan rencana tahap berikutnya.

## Cara menjalankan desktop

```bash
python -m pip install -r requirements.txt
python -m src.main
```

## Cara menjalankan API pengembangan

```bash
# Atur token rahasia terlebih dahulu
# Linux/macOS:
export BGAP_SYNC_API_TOKEN='ganti-token-acak-panjang'
python run_sync_server.py

# Windows PowerShell:
$env:BGAP_SYNC_API_TOKEN='ganti-token-acak-panjang'
python run_sync_server.py
```

API default listen di `127.0.0.1:8765`. Untuk uji dari ponsel di LAN, set `BGAP_SYNC_HOST=0.0.0.0` dan gunakan IP komputer server. Jangan expose tanpa HTTPS dan pengamanan jaringan.

## Hasil validasi yang dilakukan

- `python -m compileall -q src run_sync_server.py` — berhasil.
- `python -m unittest discover -s tests -v` — 14 tes lulus.
- Pemeriksaan UI langsung belum dapat dilakukan pada lingkungan ini karena PyQt5 tidak terpasang.
- Endpoint Flask belum diuji dengan test-client pada lingkungan ini karena Flask tidak terpasang di runtime; Flask sudah dicantumkan di `requirements.txt` dan akan dipasang pada workflow build.
- Installer dan aplikasi belum diuji langsung pada Windows 7/10/11.

## Batasan penting

Ini bukan sinkronisasi Android produksi. Belum ada aplikasi Android/APK, sinkronisasi dua arah penuh, offline queue, idempotency, ACK per perangkat, conflict resolution, dan sertifikasi keamanan. PO juga belum membuat hutang/faktur pembelian otomatis. Lihat dokumentasi Android untuk daftar pekerjaan sebelum produksi.

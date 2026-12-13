# BGAP POS v6.9 — Paket Windows + Android

## Isi paket
- `src/`: aplikasi Desktop PyQt, layanan transaksi, database, laporan, API v1/v2.
- `android/`: aplikasi Android Kotlin + Jetpack Compose, CameraX/ML Kit scanner, Room, WorkManager.
- `.github/workflows/build.yml`: build Windows x86/x64, APK Android, emulator UI tests, dan source ZIP.
- `installer/`: konfigurasi Inno Setup.
- `docs/V6.9-STATUS.md`: status implementasi dan batasan rilis.

## Modul Android yang sudah memiliki alur nyata
- Login akun kasir Desktop ke API v2.
- Dashboard dan health check.
- Daftar/pencarian barang dan form tambah barang.
- Scan barcode/IMEI dan lookup unit HP.
- Keranjang penjualan dan checkout tunai/lunas.
- Daftar dan form tambah pelanggan.
- Daftar akun kas/bank dan mutasi masuk/keluar.
- Daftar supplier dan form pembelian satu baris (termasuk satu IMEI untuk qty 1).
- Biaya operasional.
- Status antrean WorkManager, retry, cursor dan inbox event lokal.

## Modul yang belum setara Desktop
Form edit/hapus barang dan pelanggan, CRUD supplier, penjualan kredit/parsial, pelunasan hutang/piutang, pembelian multi-item/PO, retur, opname, garansi, laporan Android, serta penerapan event sync ke tabel bisnis lokal masih belum selesai. Rincian ada di `docs/V6.9-STATUS.md`.

## Build GitHub Actions
1. Buat repository GitHub baru.
2. Ekstrak ZIP ini dan upload isi folder `BGAP-POS-v6` ke root repository (jangan upload folder pembungkus tambahan).
3. Buka tab Actions dan jalankan `BGAP POS v6.9 - Windows + Android Build`.
4. Unduh artifacts Windows x86/x64, Android APKs, dan Full Source.

Build Android memerlukan JDK 17, Gradle 8.9 dan Android SDK API 35; workflow mengaturnya otomatis. Windows build memasang Python 3.8.10 dan Inno Setup.

## APK release signing
Tambahkan repository secrets `BGAP_KEYSTORE_BASE64`, `BGAP_KEYSTORE_PASSWORD`, `BGAP_KEY_ALIAS`, `BGAP_KEY_PASSWORD`. Tanpa secrets, APK release tetap dibangun namun tidak ditandatangani. Jangan kehilangan keystore yang digunakan untuk rilis produksi.

## Server
API dijalankan melalui `run_sync_server.py`. Untuk penggunaan produksi, jalankan di belakang WSGI server dan reverse proxy HTTPS dengan firewall/VPN. Jangan expose Flask development server ke internet. Android release menolak HTTP/cleartext.

## Pengujian yang telah dilakukan pada paket ini
- `python -m compileall -q src run_sync_server.py`: lulus.
- `python -m unittest discover -s tests -v`: 14 lulus, 4 tes API dilewati karena Flask tidak tersedia pada lingkungan pembuatan ZIP.
- YAML workflow berhasil diparse secara lokal.
- ZIP diuji dengan `unzip -t`.
- Build Gradle/APK dan installer Windows belum dieksekusi pada lingkungan ini; keberhasilan harus dikonfirmasi pada GitHub Actions.


## Catatan perbaikan v6.9.1 berdasarkan log GitHub Actions

- Output koneksi database menggunakan teks ASCII `[OK]`, menghindari `UnicodeEncodeError` pada Windows CP1252.
- Job Windows menetapkan `PYTHONIOENCODING=utf-8` dan `PYTHONUTF8=1`.
- Setup Android SDK secara eksplisit hanya meminta `platform-tools`, bukan paket `tools` lama yang sudah tidak tersedia.
- Setup SDK yang sama diterapkan pada job APK dan seluruh job emulator API 23–35.

Catatan: hasil build APK/installer tetap harus dikonfirmasi dari run GitHub Actions setelah patch ini diunggah. APK belum boleh dianggap teruji sebelum job `:app:assembleDebug`, `:app:assembleRelease`, dan pengujian emulator benar-benar selesai.

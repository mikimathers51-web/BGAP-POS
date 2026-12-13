# Panduan Build BGAP POS v6.9 di GitHub Actions

1. Ekstrak ZIP ini.
2. Upload seluruh isi folder `BGAP-POS-v6` ke repository GitHub (isi folder harus berada di root repository, termasuk `.github/workflows/build.yml`).
3. Pastikan nama branch `main` atau `master`.
4. Buka tab **Actions**, aktifkan Actions bila diminta, lalu jalankan workflow **BGAP POS v6.9 - Windows + Android Build** melalui **Run workflow**. Workflow juga berjalan otomatis saat push ke branch `main`/`master` atau saat tag `v*` didorong.
5. Tunggu seluruh job selesai. Jika salah satu job merah, buka log job tersebut; artifact dari job yang gagal tidak akan tersedia.
6. Buka run yang sukses, bagian **Artifacts**, lalu unduh paket Windows x86, Windows x64, dan Android APK.

## Output

- Windows x86: `BGAP-POS-v6.9-Windows-x86`
- Windows x64: `BGAP-POS-v6.9-Windows-x64`
- Android: `BGAP-POS-v6.9-Android-APKs`
- Source: `BGAP-POS-v6.9-Full-Source`

## Penting

- Android debug APK ditandatangani otomatis untuk pengujian. APK release ditandatangani jika seluruh signing secrets tersedia; tanpa secrets, APK release unsigned.
- Build berhasil hanya membuktikan source berhasil dikompilasi. UI penjualan memiliki cart/checkout dasar untuk pembayaran lunas tunai; beberapa modul desktop belum tersedia di Android, dan sinkronisasi dua arah belum selesai.
- Kompatibilitas installer Windows dengan Windows 7/10/11 harus diuji pada perangkat/VM masing-masing; workflow tidak membuktikan kompatibilitas runtime semua versi Windows.

## Android operational foundation v6.9
Android app includes login, dashboard, item search/create, IMEI lookup, camera scan routing, customer list/create, cash/bank mutation, one-line purchase, expense entry, and sync status. Backend v2 includes device tokens, item/customer APIs, IMEI lookup, atomic cash sales, purchases and expenses, per-device ACK, audit log and idempotency support. See `docs/ANDROID-RELEASE-CHECKLIST-v6.9.md` for scope and remaining limitations.


## Release APK signing
Tambahkan repository Actions secrets `BGAP_KEYSTORE_BASE64`, `BGAP_KEYSTORE_PASSWORD`, `BGAP_KEY_ALIAS`, dan `BGAP_KEY_PASSWORD`. Jika secrets tidak diisi, APK release akan dibuat unsigned. Simpan backup keystore di tempat aman.

## Android QA
Workflow menjalankan UI instrumentation tests pada API 23, 24, 26, 28, 29, 30, 31, 33, 34, dan 35. Pengujian fisik kamera/barcode (terutama cahaya rendah dan barcode rusak) tetap harus dilakukan manual. Lihat `docs/ANDROID-RELEASE-CHECKLIST-v6.9.md`.


## Patch v6.9.1

- Windows: UTF-8 environment dan log database ASCII.
- Android: setup SDK tidak lagi meminta package `tools` yang deprecated.

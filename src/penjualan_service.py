"""Logika simpan penjualan (tanpa UI) — atomik, tervalidasi, dan bisa dites.

Semua langkah (header, detail, stok, IMEI, kas, piutang) berjalan dalam SATU
transaksi: kalau satu langkah gagal, semuanya di-rollback.
"""
import calendar
from datetime import date, datetime

METODE_BAYAR = [
    ("tunai", "Tunai"),
    ("transfer", "Transfer Bank"),
    ("qris", "QRIS"),
    ("debit", "Kartu Debit / EDC"),
    ("kredit", "Kredit / Piutang"),
]
METODE_LABEL = dict(METODE_BAYAR)


class PenjualanError(Exception):
    """Error validasi / bisnis yang aman ditampilkan ke kasir."""


# ---------------------------------------------------------------- helpers
def parse_num(text, default=0.0):
    """'1.500.000' / 'Rp 1.500.000' / '1500000' / '1500000,50' -> float.
    Raise ValueError kalau bukan angka."""
    t = str(text or "").strip().lower().replace("rp", "").replace(" ", "")
    if not t:
        return float(default)
    t = t.replace(".", "").replace(",", ".")
    return float(t)


def rp(n):
    """Format rupiah gaya Indonesia: Rp 1.500.000"""
    return "Rp " + f"{float(n or 0):,.0f}".replace(",", ".")


def add_months(d, months):
    """Tambah bulan ke date, aman untuk akhir bulan (31 Jan + 1 bln = 28/29 Feb)."""
    m = d.month - 1 + int(months)
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def _db(database=None):
    if database is not None:
        return database
    from src.database import db
    return db


def generate_no_faktur(database=None, today=None):
    d = _db(database)
    today = (today or datetime.now()).strftime("%y%m%d")
    last = d.fetchone(
        "SELECT no_faktur FROM penjualan WHERE no_faktur LIKE %s ORDER BY id DESC LIMIT 1",
        (f"PJ-{today}%",),
    )
    n = int(last["no_faktur"].split("-")[-1]) + 1 if last else 1
    return f"PJ-{today}-{n:04d}"


def cari_imei(imei, database=None):
    """Info lengkap sebuah IMEI (untuk scan di kasir / cek garansi)."""
    d = _db(database)
    return d.fetchone(
        """
        SELECT i.id, i.imei, i.status, i.barang_id, i.pembelian_id, i.penjualan_id,
               i.tgl_jual, i.garansi_sampai, i.harga_jual,
               b.kode, b.nama, b.harga_jual AS harga_master, b.harga_beli,
               b.garansi_bulan, b.is_serial,
               p.no_faktur AS faktur_jual, p.tanggal AS tanggal_jual,
               pl.nama AS pembeli, pl.telepon AS telp_pembeli
        FROM imei i
        JOIN barang b ON b.id = i.barang_id
        LEFT JOIN penjualan p ON p.id = i.penjualan_id
        LEFT JOIN pelanggan pl ON pl.id = p.pelanggan_id
        WHERE i.imei = %s
        """,
        (str(imei).strip().upper(),),
    )


def modal_imei(imei_id, fallback=0.0, database=None):
    """Harga modal asli sebuah unit (dari faktur pembelian), fallback ke harga_beli master."""
    d = _db(database)
    row = d.fetchone(
        """
        SELECT pd.harga FROM imei i
        JOIN pembelian_detail pd
          ON pd.pembelian_id = i.pembelian_id AND pd.barang_id = i.barang_id
        WHERE i.id = %s
        """,
        (imei_id,),
    )
    if row and float(row["harga"] or 0) > 0:
        return float(row["harga"])
    return float(fallback or 0)


# ------------------------------------------------------------------ simpan
def simpan_penjualan(*, items, metode, kas_id, bayar, diskon=0.0,
                     pelanggan_id=None, jatuh_tempo=None, catatan="",
                     operator="admin", waktu=None, database=None):
    """Simpan penjualan secara atomik. Return dict ringkasan.

    items: list of dict dengan kunci
        barang_id, qty, harga, harga_beli, garansi_bulan, imei_ids (list)
    jatuh_tempo: date (wajib untuk metode 'kredit')
    """
    d = _db(database)
    waktu = waktu or datetime.now()

    # ---- validasi input (sebelum menyentuh database)
    if not items:
        raise PenjualanError("Keranjang kosong.")
    if metode not in METODE_LABEL:
        raise PenjualanError("Metode pembayaran tidak valid.")

    total = 0.0
    for it in items:
        if int(it["qty"]) <= 0:
            raise PenjualanError(f"Qty {it.get('nama', '')} harus lebih dari 0.")
        if float(it["harga"]) <= 0:
            raise PenjualanError(f"Harga {it.get('nama', '')} harus lebih dari 0.")
        total += float(it["harga"]) * int(it["qty"])

    diskon = float(diskon or 0)
    bayar = float(bayar or 0)
    if diskon < 0 or diskon > total:
        raise PenjualanError("Diskon tidak boleh negatif atau melebihi total.")
    grand_total = total - diskon

    sisa_piutang = 0.0
    if metode == "kredit":
        if not pelanggan_id:
            raise PenjualanError("Penjualan kredit wajib memilih pelanggan (bukan 'Umum').")
        if not jatuh_tempo:
            raise PenjualanError("Isi tanggal jatuh tempo untuk penjualan kredit.")
        if jatuh_tempo < waktu.date():
            raise PenjualanError("Jatuh tempo tidak boleh sebelum tanggal transaksi.")
        if bayar < 0 or bayar >= grand_total:
            raise PenjualanError("DP harus ≥ 0 dan lebih kecil dari total (sisanya jadi piutang).")
        sisa_piutang = grand_total - bayar
        uang_masuk = bayar
        kembali = 0.0
        status = "piutang"
    elif metode == "tunai":
        if bayar < grand_total:
            raise PenjualanError("Uang bayar kurang.")
        uang_masuk = grand_total
        kembali = bayar - grand_total
        status = "lunas"
    else:  # transfer / qris / debit: nominal pas
        bayar = grand_total
        uang_masuk = grand_total
        kembali = 0.0
        status = "lunas"

    tgl_str = waktu.strftime("%Y-%m-%d %H:%M:%S")
    hasil_items = []

    try:
        no_faktur = generate_no_faktur(d, waktu)

        d.execute(
            """
            INSERT INTO penjualan (no_faktur, tanggal, pelanggan_id, total, diskon, ppn,
                grand_total, tunai, kembali, kas_id, operator,
                metode_bayar, status, jatuh_tempo, catatan)
            VALUES (%s, %s, %s, %s, %s, 0, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (no_faktur, tgl_str, pelanggan_id, total, diskon, grand_total,
             bayar, kembali, kas_id, operator, metode, status,
             jatuh_tempo.strftime("%Y-%m-%d") if jatuh_tempo else None,
             catatan or None),
            commit=False,
        )
        penjualan_id = d.lastrowid

        for it in items:
            barang = d.fetchone("SELECT * FROM barang WHERE id = %s", (it["barang_id"],))
            if not barang:
                raise PenjualanError("Barang tidak ditemukan (mungkin sudah dihapus).")
            qty = int(it["qty"])
            harga = float(it["harga"])
            is_serial = (barang.get("is_serial") or "N") == "Y"
            garansi_bulan = int(it.get("garansi_bulan") or barang.get("garansi_bulan") or 0)
            garansi_sampai = (
                add_months(waktu.date(), garansi_bulan) if garansi_bulan > 0 else None
            )

            stok_awal = int(barang["stok"] or 0)
            if stok_awal < qty:
                raise PenjualanError(
                    f"Stok {barang['nama']} tidak cukup (tersisa {stok_awal}, diminta {qty})."
                )

            if is_serial:
                imei_ids = it.get("imei_ids") or []
                if len(imei_ids) != qty:
                    raise PenjualanError(
                        f"{barang['nama']}: jumlah IMEI ({len(imei_ids)}) tidak sama dengan qty ({qty})."
                    )
                for imei_id in imei_ids:
                    d.execute(
                        """
                        UPDATE imei SET status = 'sold', penjualan_id = %s,
                               harga_jual = %s, tgl_jual = %s, garansi_sampai = %s
                        WHERE id = %s AND barang_id = %s AND status = 'ready'
                        """,
                        (penjualan_id, harga, tgl_str,
                         garansi_sampai.strftime("%Y-%m-%d") if garansi_sampai else None,
                         imei_id, barang["id"]),
                        commit=False,
                    )
                    if d.rowcount != 1:
                        raise PenjualanError(
                            f"IMEI untuk {barang['nama']} sudah tidak tersedia "
                            "(mungkin baru saja terjual). Hapus item lalu pilih IMEI lain."
                        )

            d.execute(
                """
                INSERT INTO penjualan_detail (penjualan_id, barang_id, qty, harga, subtotal, harga_beli)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (penjualan_id, barang["id"], qty, harga, harga * qty,
                 float(it.get("harga_beli") or barang["harga_beli"] or 0)),
                commit=False,
            )
            d.execute(
                "UPDATE barang SET stok = stok - %s WHERE id = %s",
                (qty, barang["id"]),
                commit=False,
            )
            d.execute(
                """
                INSERT INTO stok_history (barang_id, tanggal, tipe, qty, stok_awal, stok_akhir, referensi, keterangan)
                VALUES (%s, %s, 'out', %s, %s, %s, %s, 'Penjualan')
                """,
                (barang["id"], tgl_str, qty, stok_awal, stok_awal - qty, no_faktur),
                commit=False,
            )
            hasil_items.append({**it, "garansi_sampai": garansi_sampai})

        if kas_id and uang_masuk > 0:
            d.execute(
                "UPDATE kas SET saldo = saldo + %s WHERE id = %s",
                (uang_masuk, kas_id),
                commit=False,
            )
            d.execute(
                "INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'masuk',%s,%s,%s,%s)",
                (kas_id, uang_masuk, no_faktur, "Penerimaan penjualan" + (" (DP kredit)" if metode == "kredit" else ""), operator),
                commit=False,
            )
        if sisa_piutang > 0:
            d.execute(
                "UPDATE pelanggan SET saldo_piutang = COALESCE(saldo_piutang,0) + %s WHERE id = %s",
                (sisa_piutang, pelanggan_id),
                commit=False,
            )

        d.commit()
    except Exception:
        d.rollback()
        raise

    return {
        "penjualan_id": penjualan_id,
        "no_faktur": no_faktur,
        "tanggal": waktu,
        "total": total,
        "diskon": diskon,
        "grand_total": grand_total,
        "bayar": bayar,
        "kembali": kembali,
        "sisa_piutang": sisa_piutang,
        "jatuh_tempo": jatuh_tempo,
        "metode": metode,
        "status": status,
        "items": hasil_items,
    }

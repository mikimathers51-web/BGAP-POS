"""Retur penjualan (tanpa UI) — atomik dan bisa dites.

Satu retur = satu unit HP (per IMEI) atau satu barang non-serial (qty).
Semua perubahan (catatan retur, status IMEI, stok, kas, piutang) dalam SATU
transaksi: kalau gagal, tidak ada yang berubah.
"""
from datetime import datetime, date

from src.penjualan_service import modal_imei, cari_imei, _db

ALASAN = [
    ("salah_beli", "Salah beli / berubah pikiran"),
    ("cacat", "Barang cacat / rusak"),
    ("garansi", "Klaim garansi"),
]
KONDISI = [
    ("baik", "Baik — kembali ke stok, bisa dijual lagi"),
    ("rusak", "Rusak — tidak dijual (menunggu klaim ke supplier)"),
]
PENYELESAIAN = [
    ("uang", "Uang kembali"),
    ("piutang", "Kurangi piutang pelanggan"),
    ("tukar", "Tukar unit lain (nilai jadi diskon di penjualan baru)"),
]
ALASAN_LABEL = dict(ALASAN)
KONDISI_LABEL = dict(KONDISI)
PENYELESAIAN_LABEL = dict(PENYELESAIAN)

BATAS_HARI_SALAH_BELI = 7  # retur "salah beli" lewat batas ini butuh konfirmasi


class ReturError(Exception):
    """Error validasi / bisnis yang aman ditampilkan ke kasir."""


def generate_no_retur(database=None, now=None):
    d = _db(database)
    today = (now or datetime.now()).strftime("%y%m%d")
    last = d.fetchone(
        "SELECT no_retur FROM retur_penjualan WHERE no_retur LIKE %s ORDER BY id DESC LIMIT 1",
        (f"RT-{today}%",),
    )
    n = int(last["no_retur"].split("-")[-1]) + 1 if last else 1
    return f"RT-{today}-{n:04d}"


def _hari_sejak(tanggal, now=None):
    try:
        t = date.fromisoformat(str(tanggal)[:10])
    except ValueError:
        return 0
    return ((now or datetime.now()).date() - t).days


def _items_faktur(d, penjualan_id, now=None):
    """Semua item sebuah faktur yang MASIH bisa diretur."""
    p = d.fetchone(
        """
        SELECT p.*, pl.nama AS pelanggan_nama, pl.telepon AS pelanggan_telp
        FROM penjualan p LEFT JOIN pelanggan pl ON pl.id = p.pelanggan_id
        WHERE p.id = %s
        """,
        (penjualan_id,),
    )
    if not p:
        return []
    total = float(p["total"] or 0)
    ratio = float(p["diskon"] or 0) / total if total > 0 else 0.0
    base = {
        "penjualan_id": p["id"],
        "no_faktur": p["no_faktur"],
        "tanggal": p["tanggal"],
        "hari_sejak": _hari_sejak(p["tanggal"], now),
        "pelanggan_id": p["pelanggan_id"],
        "pelanggan": p.get("pelanggan_nama") or "Umum",
        "telp": p.get("pelanggan_telp") or "",
        "status_faktur": p.get("status") or "lunas",
        "metode": p.get("metode_bayar") or "tunai",
    }
    items = []

    # --- unit serial (HP) yang masih berstatus sold pada faktur ini
    for r in d.fetchall(
        """
        SELECT i.id AS imei_id, i.imei, i.barang_id, i.harga_jual, i.garansi_sampai,
               b.kode, b.nama
        FROM imei i JOIN barang b ON b.id = i.barang_id
        WHERE i.penjualan_id = %s AND i.status = 'sold'
        ORDER BY i.id
        """,
        (penjualan_id,),
    ):
        harga = float(r["harga_jual"] or 0)
        if harga <= 0:  # faktur lama (sebelum v4): ambil dari detail
            dd = d.fetchone(
                "SELECT harga FROM penjualan_detail WHERE penjualan_id = %s AND barang_id = %s",
                (penjualan_id, r["barang_id"]),
            )
            harga = float(dd["harga"]) if dd else 0.0
        items.append({
            **base,
            "is_serial": True, "imei_id": r["imei_id"], "imei": r["imei"],
            "barang_id": r["barang_id"], "kode": r["kode"], "nama": r["nama"],
            "garansi_sampai": str(r["garansi_sampai"] or "")[:10],
            "qty_max": 1, "harga": harga,
            "nilai_unit": float(round(harga * (1 - ratio))),
            "modal_unit": modal_imei(r["imei_id"], 0, d),
        })

    # --- barang non-serial (aksesori): sisa qty yang belum diretur
    for r in d.fetchall(
        """
        SELECT pd.barang_id, SUM(pd.qty) AS qty, MAX(pd.harga) AS harga,
               MAX(pd.harga_beli) AS modal, b.kode, b.nama, b.harga_beli
        FROM penjualan_detail pd JOIN barang b ON b.id = pd.barang_id
        WHERE pd.penjualan_id = %s AND COALESCE(b.is_serial, 'N') <> 'Y'
        GROUP BY pd.barang_id, b.kode, b.nama, b.harga_beli
        """,
        (penjualan_id,),
    ):
        sudah = d.fetchone(
            "SELECT COALESCE(SUM(qty), 0) AS q FROM retur_penjualan "
            "WHERE penjualan_id = %s AND barang_id = %s AND imei_id IS NULL",
            (penjualan_id, r["barang_id"]),
        )["q"]
        sisa = int(r["qty"]) - int(sudah)
        if sisa <= 0:
            continue
        harga = float(r["harga"] or 0)
        items.append({
            **base,
            "is_serial": False, "imei_id": None, "imei": "",
            "barang_id": r["barang_id"], "kode": r["kode"], "nama": r["nama"],
            "garansi_sampai": "",
            "qty_max": sisa, "harga": harga,
            "nilai_unit": float(round(harga * (1 - ratio))),
            "modal_unit": float(r["modal"] or 0) or float(r["harga_beli"] or 0),
        })
    return items


def cari_item_retur(keyword, database=None, now=None):
    """Cari item yang bisa diretur dari IMEI atau nomor faktur."""
    d = _db(database)
    kw = (keyword or "").strip().upper()
    if not kw:
        return []
    row = d.fetchone("SELECT id, status, penjualan_id FROM imei WHERE imei = %s", (kw,))
    if row:
        if row["status"] == "sold" and row["penjualan_id"]:
            return [i for i in _items_faktur(d, row["penjualan_id"], now)
                    if i["imei_id"] == row["id"]]
        return []
    f = d.fetchone("SELECT id FROM penjualan WHERE no_faktur = %s", (kw,))
    return _items_faktur(d, f["id"], now) if f else []


def alasan_tidak_ditemukan(keyword, database=None):
    """Pesan ramah kalau pencarian retur kosong."""
    d = _db(database)
    kw = (keyword or "").strip().upper()
    info = cari_imei(kw, d)
    if info:
        if info["status"] == "ready":
            return f"IMEI {kw} berstatus ready (belum pernah terjual atau sudah diretur)."
        if info["status"] == "return":
            return f"IMEI {kw} sudah berstatus return/rusak (sudah diretur)."
        return f"IMEI {kw} tidak bisa diretur (status: {info['status']})."
    if d.fetchone("SELECT id FROM penjualan WHERE no_faktur = %s", (kw,)):
        return "Semua item pada faktur ini sudah diretur."
    return f"IMEI / No. Faktur '{keyword}' tidak ditemukan."


def riwayat_retur(limit=50, database=None):
    d = _db(database)
    return d.fetchall(
        """
        SELECT r.no_retur, r.tanggal, p.no_faktur, b.nama, r.imei, r.qty,
               r.alasan, r.kondisi, r.penyelesaian, r.nilai
        FROM retur_penjualan r
        JOIN penjualan p ON p.id = r.penjualan_id
        JOIN barang b ON b.id = r.barang_id
        ORDER BY r.id DESC LIMIT %s
        """,
        (int(limit),),
    )


# ------------------------------------------------------------------ proses
def proses_retur(*, item, qty, alasan, kondisi, penyelesaian, jumlah,
                 kas_id=None, catatan="", operator="admin", waktu=None, database=None):
    """Proses retur secara atomik. `item` = dict dari cari_item_retur()."""
    d = _db(database)
    waktu = waktu or datetime.now()

    if alasan not in ALASAN_LABEL:
        raise ReturError("Alasan retur tidak valid.")
    if kondisi not in KONDISI_LABEL:
        raise ReturError("Kondisi barang tidak valid.")
    if penyelesaian not in PENYELESAIAN_LABEL:
        raise ReturError("Penyelesaian tidak valid.")

    try:
        # Ambil ulang dari database (anti data basi: IMEI mungkin sudah diretur kasir lain)
        segar = None
        for it in _items_faktur(d, item["penjualan_id"], waktu):
            if item["is_serial"] and it["imei_id"] == item["imei_id"]:
                segar = it
            elif (not item["is_serial"]) and (not it["is_serial"]) and it["barang_id"] == item["barang_id"]:
                segar = it
        if not segar:
            raise ReturError("Item ini sudah tidak bisa diretur (mungkin sudah diretur sebelumnya).")

        qty = 1 if segar["is_serial"] else int(qty)
        if qty < 1 or qty > segar["qty_max"]:
            raise ReturError(f"Qty retur harus 1 sampai {segar['qty_max']}.")

        nilai_max = segar["nilai_unit"] * qty
        jumlah = float(jumlah or 0)
        if jumlah < 0 or jumlah > nilai_max + 0.5:
            raise ReturError(f"Jumlah retur maksimal Rp {nilai_max:,.0f} (nilai yang dibayar pelanggan).".replace(",", "."))
        if penyelesaian in ("uang", "piutang") and jumlah <= 0:
            raise ReturError("Jumlah retur harus lebih dari 0.")

        # ---- tentukan arus uang
        uang_keluar = piutang_dikurangi = nilai_kredit = 0.0
        if penyelesaian == "uang":
            uang_keluar = jumlah
        elif penyelesaian == "piutang":
            if segar["status_faktur"] != "piutang" or not segar["pelanggan_id"]:
                raise ReturError("Faktur ini bukan penjualan kredit, tidak ada piutang yang bisa dikurangi.")
            sal = d.fetchone("SELECT saldo_piutang FROM pelanggan WHERE id = %s", (segar["pelanggan_id"],))
            saldo = float(sal["saldo_piutang"] or 0) if sal else 0.0
            piutang_dikurangi = min(jumlah, saldo)
            uang_keluar = jumlah - piutang_dikurangi  # sisa (kalau piutang sudah lunas) dikembalikan tunai
        else:
            nilai_kredit = jumlah

        if uang_keluar > 0:
            if not kas_id:
                raise ReturError("Pilih kas sumber uang kembali.")
            kas = d.fetchone("SELECT saldo, nama FROM kas WHERE id = %s", (kas_id,))
            if not kas or float(kas["saldo"] or 0) < uang_keluar:
                raise ReturError(
                    f"Saldo kas kurang untuk uang kembali Rp {uang_keluar:,.0f}.".replace(",", "."))

        modal_kembali = segar["modal_unit"] * qty if kondisi == "baik" else 0.0
        tgl = waktu.strftime("%Y-%m-%d %H:%M:%S")
        no_retur = generate_no_retur(d, waktu)

        d.execute(
            """
            INSERT INTO retur_penjualan (no_retur, tanggal, penjualan_id, barang_id, imei_id, imei,
                qty, nilai, modal, alasan, kondisi, penyelesaian,
                uang_keluar, piutang_dikurangi, nilai_kredit, kas_id, catatan, operator)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """,
            (no_retur, tgl, segar["penjualan_id"], segar["barang_id"],
             segar["imei_id"], segar["imei"] or None, qty, jumlah, modal_kembali,
             alasan, kondisi, penyelesaian, uang_keluar, piutang_dikurangi, nilai_kredit,
             kas_id, catatan or None, operator),
            commit=False,
        )

        # ---- IMEI: baik -> ready (bisa dijual lagi), rusak -> return (tidak dijual)
        if segar["is_serial"]:
            status_baru = "ready" if kondisi == "baik" else "return"
            d.execute(
                """
                UPDATE imei SET status = %s, penjualan_id = NULL, tgl_jual = NULL,
                       garansi_sampai = NULL, harga_jual = 0
                WHERE id = %s AND status = 'sold' AND penjualan_id = %s
                """,
                (status_baru, segar["imei_id"], segar["penjualan_id"]),
                commit=False,
            )
            if d.rowcount != 1:
                raise ReturError("Status IMEI sudah berubah, retur dibatalkan. Coba cari ulang.")

        # ---- stok kembali hanya kalau kondisi baik
        if kondisi == "baik":
            b = d.fetchone("SELECT stok FROM barang WHERE id = %s", (segar["barang_id"],))
            stok_awal = int(b["stok"] or 0)
            d.execute("UPDATE barang SET stok = stok + %s WHERE id = %s",
                      (qty, segar["barang_id"]), commit=False)
            d.execute(
                """
                INSERT INTO stok_history (barang_id, tanggal, tipe, qty, stok_awal, stok_akhir, referensi, keterangan)
                VALUES (%s, %s, 'in', %s, %s, %s, %s, 'Retur penjualan')
                """,
                (segar["barang_id"], tgl, qty, stok_awal, stok_awal + qty, no_retur),
                commit=False,
            )

        if uang_keluar > 0:
            d.execute("UPDATE kas SET saldo = saldo - %s WHERE id = %s",
                      (uang_keluar, kas_id), commit=False)
        if piutang_dikurangi > 0:
            d.execute(
                "UPDATE pelanggan SET saldo_piutang = COALESCE(saldo_piutang,0) - %s WHERE id = %s",
                (piutang_dikurangi, segar["pelanggan_id"]), commit=False)

        d.commit()
    except Exception:
        d.rollback()
        raise

    return {
        "no_retur": no_retur, "no_faktur": segar["no_faktur"], "nama": segar["nama"],
        "imei": segar["imei"], "qty": qty, "jumlah": jumlah, "kondisi": kondisi,
        "penyelesaian": penyelesaian, "uang_keluar": uang_keluar,
        "piutang_dikurangi": piutang_dikurangi, "nilai_kredit": nilai_kredit,
    }

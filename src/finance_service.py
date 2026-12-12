"""Ringkasan laba bersih dan arus kas BGAP POS."""
from src.database import db


def laba_bersih(dari, sampai):
    """Laba kotor = penjualan detail - HPP; retur mengurangi keduanya.
    Laba bersih operasional = laba kotor - biaya operasional.
    Angka belum memasukkan pajak, penyusutan, dan biaya non-operasional."""
    jual = db.fetchone("""SELECT COALESCE(SUM(pd.subtotal),0) penjualan,
        COALESCE(SUM(pd.qty * CASE WHEN COALESCE(pd.harga_beli,0)>0 THEN pd.harga_beli ELSE b.harga_beli END),0) hpp
        FROM penjualan_detail pd JOIN penjualan p ON p.id=pd.penjualan_id JOIN barang b ON b.id=pd.barang_id
        WHERE date(p.tanggal) BETWEEN %s AND %s""", (dari, sampai)) or {}
    retur = db.fetchone("SELECT COALESCE(SUM(nilai),0) penjualan, COALESCE(SUM(modal),0) hpp FROM retur_penjualan WHERE date(tanggal) BETWEEN %s AND %s", (dari, sampai)) or {}
    biaya = db.fetchone("SELECT COALESCE(SUM(jumlah),0) total FROM biaya_operasional WHERE date(tanggal) BETWEEN %s AND %s", (dari, sampai)) or {}
    penjualan_bersih = float(jual.get('penjualan') or 0)-float(retur.get('penjualan') or 0)
    hpp_bersih = float(jual.get('hpp') or 0)-float(retur.get('hpp') or 0)
    laba_kotor = penjualan_bersih-hpp_bersih
    total_biaya = float(biaya.get('total') or 0)
    return {'penjualan_bersih':penjualan_bersih,'hpp_bersih':hpp_bersih,'laba_kotor':laba_kotor,'biaya_operasional':total_biaya,'laba_bersih':laba_kotor-total_biaya}


def arus_kas(dari, sampai, kas_id=None):
    sql = "SELECT m.tanggal,m.tipe,m.jumlah,m.referensi,m.keterangan,m.kas_id,k.nama AS akun FROM kas_mutasi m LEFT JOIN kas k ON k.id=m.kas_id WHERE date(m.tanggal) BETWEEN %s AND %s"
    params=[dari,sampai]
    if kas_id:
        sql += " AND m.kas_id=%s"; params.append(kas_id)
    sql += " ORDER BY m.tanggal,m.id"
    rows=db.fetchall(sql,tuple(params))
    masuk=sum(float(r.get('jumlah') or 0) for r in rows if r.get('tipe')=='masuk')
    keluar=sum(float(r.get('jumlah') or 0) for r in rows if r.get('tipe')=='keluar')
    return {'rows':rows,'masuk':masuk,'keluar':keluar,'bersih':masuk-keluar}
